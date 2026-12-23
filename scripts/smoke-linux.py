"""Run from the extracted Linux bundle inside an X server."""

import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace


def stop_process(process, *, process_group=False):
    if process.poll() is None:
        if process_group:
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        if process_group:
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        process.wait(timeout=15)


def check_window(process, title):
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline and process.poll() is None:
            result = subprocess.run(
                ["xdotool", "search", "--onlyvisible", "--name", f"^{title}$"],
                capture_output=True,
            )
            if result.returncode == 0 and result.stdout:
                print(f"Opened {title}", flush=True)
                return
            time.sleep(0.25)
        raise RuntimeError(f"{title} did not open (exit status {process.poll()})")
    finally:
        stop_process(process)


def check_game(process, listener, label, *, process_group=False):
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline and process.poll() is None:
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue

            # The game sends one JSON update each frame through the editor's debugger socket.
            with connection:
                connection.settimeout(15)
                decoder = json.JSONDecoder()
                remaining = ""
                for _ in range(2):
                    while True:
                        try:
                            _, end = decoder.raw_decode(remaining)
                        except json.JSONDecodeError:
                            data = connection.recv(4096)
                            if not data:
                                raise RuntimeError(f"{label} exited before sending two frame updates")
                            remaining += data.decode("ascii")
                        else:
                            remaining = remaining[end:]
                            break

            print(f"{label} sent two frame updates", flush=True)
            return
        raise RuntimeError(f"{label} did not start (exit status {process.poll()})")
    finally:
        stop_process(process, process_group=process_group)


def smoke_test(folder):
    bundle = Path.cwd()
    os.environ["HOME"] = str(folder)
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ["SDL_VIDEODRIVER"] = "x11"
    os.environ["SDL_FRAMEBUFFER_ACCELERATION"] = "0"
    os.environ["GALLIUM_DRIVER"] = "softpipe"
    os.environ["https_proxy"] = "http://127.0.0.1:1"
    os.environ["no_proxy"] = ""
    sys.path.insert(0, str(bundle))

    check_window(subprocess.Popen([bundle / "run.sh"], cwd=folder), "Game Engine 3")

    from PyQt5.QtWidgets import QApplication
    from src.modules.functions.menu import compile as compiler
    from src.modules.functions.project import createProjectDirecroryByTemplate
    from src.variables import PATH_TO_PROJECTS

    app = QApplication([])
    project = SimpleNamespace(init=lambda: None)
    createProjectDirecroryByTemplate(project, "Linux smoke test", "player-controller")
    config = Path(PATH_TO_PROJECTS, project.selectProject, "project", "project.cfg")
    settings = json.loads(config.read_text(encoding="utf-8"))
    title = "GE3 Linux smoke test"
    settings["values"]["name"]["value"] = title
    config.write_text(json.dumps(settings), encoding="utf-8")
    project.dialog = SimpleNamespace(logSignal=SimpleNamespace(emit=print), send=print)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(0.25)
        compiler.SOCKET_GLOBAL_ID = listener.getsockname()[1]

        preview = compiler.Compile.run(project)
        if preview is None:
            raise RuntimeError("The editor could not generate a preview")
        check_game(preview, listener, "Preview")

        export = folder / "Export destination"
        export.mkdir()
        compiler.Compile.saveExecutableProject(project, export)
        game = export / title / "game"
        with game.open("rb") as file:
            if file.read(4) != b"\x7fELF":
                raise RuntimeError("The exported game is not a Linux ELF executable")
        process = subprocess.Popen([game], cwd=folder, start_new_session=True)
        check_game(process, listener, "Exported game", process_group=True)
    app.quit()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="GE3 Linux smoke ") as folder:
        smoke_test(Path(folder))
