from PyQt5.QtWidgets import QApplication

import faulthandler
import asyncio
import logging
import ctypes
import os
import sys
from pathlib import Path


def main() -> None:
    os.chdir(Path(__file__).resolve().parent)
    from src.main import Main
    from src.variables import DEVELOP, RELEASE, SAVE_APPDATA_DIR, SYSTEM, VERSION

    with open(f"{SAVE_APPDATA_DIR}/Game-Engine-3/logs/log.txt", "w", encoding="utf-8"):
        pass

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s.%(msecs)03d [%(levelname)s] [%(module)s.%(funcName)s:%(lineno)d] %(message)s",
        datefmt="%d.%m.%Y %H:%M:%S",
        handlers=[
            logging.FileHandler(f"{SAVE_APPDATA_DIR}/Game-Engine-3/logs/log.txt"),
            logging.StreamHandler(sys.stdout)
        ]
    )

    logger = logging.getLogger(__name__)

    faulthandler.enable(file=open(f"{SAVE_APPDATA_DIR}/Game-Engine-3/logs/log.txt", "a"))

    def handle(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        logger.critical("fatal exception", exc_info=(exc_type, exc_value, exc_traceback))

    sys.excepthook = handle

    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"Game-Engine-3 {VERSION}")

    except AttributeError as e:
        pass

    logging.info(f"develop mode = {DEVELOP}")
    logging.info(f"program ran on \"{SYSTEM} {RELEASE}\"")

    app = QApplication(sys.argv)

    window = Main(app)
    app.setWindowIcon(window.windowIcon())

    app.exec_()

    QApplication.quit()


if __name__ == "__main__":
    main()
