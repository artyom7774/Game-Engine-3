from PyQt5.QtWidgets import QDialog, QTableWidget, QPushButton, QTextEdit, QFileDialog, QLineEdit
from PyQt5.QtCore import pyqtSignal, QSocketNotifier
from PyQt5 import QtWidgets, QtCore, Qt

from src.modules import functions

from src.variables import *

from pathlib import Path
import subprocess
import threading
import requests
import hashlib
import logging
import zipfile
import socket
import shutil
import typing
import orjson
import json
import sys
import os
import re

PROGRAM = \
"""# MADE ON GAME ENGINE %ENGINE_VERSION%

import socket
import json
import sys
import os

if __name__ == "__main__":
    entry_point = sys.executable if getattr(sys, "frozen", False) else __file__
    os.chdir(os.path.dirname(os.path.abspath(entry_point)))

import engine

SOCKET_ID = %SOCKET_ID%
SOCKET_GLOBAL_ID = %SOCKET_GLOBAL_ID%

VARIABLES = {
    "globals": %PROJECT_GLOBAL_VARIABLES%,
    "locals": %PROJECT_LOCAL_VARIABLES%,
    "objects": %PROJECT_OBJECTS_VARIABLES%
}

SETTINGS = %PROJECT_SETTINGS%
PROGRAMS = %PROJECT_PROGRAMS%
OBJECTS = %PROJECT_OBJECTS%
SCENES = %PROJECT_SCENES%
MUSIC = %PROJECT_MUSIC%

SCENE_BY_NAME = %PROJECT_SCENE_NAMES%

DEBUG = %DEBUG%

%COMPILER%

class Tps:
    def __init__(self, maxTps: int = 20, function: typing.Callable = None):
        self.maxTps = maxTps

        self.function = function

        self.start()

    def start(self):
        clock = pygame.time.Clock()

        while True:
            clock.tick(self.maxTps)

            self.function(round(clock.get_fps()))


class Game(engine.Application):
    def __init__(self, visiable: bool = True):
        engine.Application.__init__(self, initOnCreated=False, visiable=visiable)

        self.objects.collisions = engine.Collision("collision.cfg")

        self.setDebug(SETTINGS["debug"])

        self.setSize(SETTINGS["width"], SETTINGS["height"])

        if SETTINGS["full_screen_mode"]:
            self.setDisplaySize(*pygame.display.get_desktop_sizes()[0])

        self.setName(SETTINGS["name"])
        self.setIcon(SETTINGS["icon"])

        self.setFps(SETTINGS["fps"])
        self.setTps(SETTINGS["tps"])

        self.setCamera(engine.camera.StaticCamera(self, 0, 0))

        self.objectIDByName = {}
        self.objectNameByID = {}

        self.scene = None
        
        self.linkEngine = engine

        self.allObjects = OBJECTS
        self.sceneNames = SCENE_BY_NAME
        self.music = MUSIC
        
        self.loadSound = {}

        for key, value in self.music.items():
            self.loadSound[key] = pygame.mixer.Sound(value)

        self.settings = {"settings": SETTINGS, "programs": PROGRAMS, "scenes": SCENES, "variables": VARIABLES}

        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect(("localhost", SOCKET_ID))

        except BaseException:
            self.socket = None

        try:
            self.global_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.global_socket.connect(("localhost", SOCKET_GLOBAL_ID))

        except BaseException:
            self.global_socket = None
            
        self.programs = {}
        
        for key, value in PROGRAMS.items():
            self.programs[key] = Compiler(self, key, value, self.settings, DEBUG)
            
        self.loadScene(SETTINGS["start_scene"], True)
        
        for key, value in PROGRAMS.items():
            self.programs[key].init()

        for name, program in self.programs.items():
            self.programs[name].event("onLoadScene")

        self.counter = threading.Thread(target=lambda: self.tpsStart())
        self.counter.daemon = True
        self.counter.start()

        self.setMouseEvent(0, lambda: self.mouseLeftClick())
        self.setMouseEvent(2, lambda: self.mouseRightClick())

        keys = {"click": [], "press": []}

        for name, program in PROGRAMS.items():
            for id in self.programs[name].get("keyboardClick"):
                node = PROGRAMS[name]["objects"][id]
                
                if self.setKeyEvent(["KEYDOWN", node["inputs"]["key"]["standard"]], lambda command=self.programs[name], temp=id: command.start(temp)):
                    self.print(f"WARNING: not found key: {node['inputs']['key']['standard']}\\n")
            
            for id in self.programs[name].get("keyboardRelease"):
                node = PROGRAMS[name]["objects"][id]

                if self.setKeyEvent(["KEYUP", node["inputs"]["key"]["standard"]], lambda command=self.programs[name], temp=id: command.start(temp)):
                    self.print(f"WARNING: not found key: {node['inputs']['key']['standard']}\\n")
            
            for id in self.programs[name].get("keyboardPress"):
                node = PROGRAMS[name]["objects"][id]

                if self.setKeyEvent(["PRESS", node["inputs"]["key"]["standard"]], lambda command=self.programs[name], temp=id: command.start(temp)):
                    self.print(f"WARNING: not found key: {node['inputs']['key']['standard']}\\n")
            
    def print(self, text: str) -> None:
        if self.socket is not None:
            self.socket.sendall(text.encode())

        else:
            print(text)

    def update(self) -> None:
        super().update()

        if self.global_socket is not None:
            try:
                data = json.dumps(VARIABLES["globals"])
                self.global_socket.sendall(data.encode())

            except BaseException:
                pass
                
        if self.debug:
            self.updateCustomCaption(f"FPS = {round(self.clock.get_fps())} TPS = {list(self.programs.values())[0].tpsNow if len(self.programs) > 0 else '?'}")

        for key, value in self.programs.items():
            if self.programs[key].error:
                info = self.programs[key].information

                self.print(f"FATAL ERROR: {info['message']}\\n")
                self.print(f"Name: {info['display']['name']}\\nX, Y: {info['pos'][0]}, {info['pos'][1]}\\n")
                self.print("Inputs:\\n")

                text = ""

                for code, ivalue in info["inputs"].items():
                    line = f"{info['display']['text'][ivalue['name']]} = {ivalue['standard'] if ivalue['value'] is None else ivalue['value']}"

                    text = text + line + "\\n"

                self.print(text)

                exit(0)

            self.programs[key].update()

    def tpsStart(self):
        def function(tps):
            for key, value in PROGRAMS.items():
                self.programs[key].tps(tps)

        tps = Tps(SETTINGS["tps"], lambda tps: function(tps))

    def mouseLeftClick(self):
        for key, value in PROGRAMS.items():
            self.programs[key].event("mouseLeftClick")

    def mouseRightClick(self):
        for key, value in PROGRAMS.items():
            self.programs[key].event("mouseRightClick")

    def loadScene(self, scene, start: bool = False):
        self.objects = engine.ObjectGroup(self)
        self.objects.init()
        
        self.objects.collisions = engine.Collision("collision.cfg")
        
        cameraFocusObjectFind = False

        self.scene = scene

        for key, value in SCENES[scene]["objects"].items():
            type = value["type"]
            variables = value["variables"]
            
            if "animation" in variables:
                variables["animator"] = engine.Animator(self, None, variables["animation"])

            obj = getattr(engine.objects, type)(self, **variables)
            
            if "animation" in variables:
                obj.animator.obj = obj
    
                obj.animator.init()

            if scene not in self.objectIDByName:
                self.objectIDByName[scene] = {}

            if scene not in self.objectNameByID:
                self.objectNameByID[scene] = {}

            self.objectIDByName[scene][key] = obj.id
            self.objectNameByID[scene][str(obj.id)] = key

            self.objects.add(obj)

            if SCENES[scene]["focus"] is not None and key == SCENES[scene]["focus"]:
                self.setCamera(engine.camera.FocusCamera(self, obj))
                
                cameraFocusObjectFind = True

        if not cameraFocusObjectFind:
            self.setCamera(engine.camera.StaticCamera(self, 0, 0))
        
        if not start:
            for name, program in self.programs.items():
                program.event("onLoadScene")


if __name__ == "__main__":
    game = Game()
    game.start()
"""


def getTruePath(path):
    path = os.path.normpath(path).replace(os.path.join(SAVE_APPDATA_DIR, "Game-Engine-3"), "")

    if path.startswith("/"):
        path = path.replace("/", "", 1)

    if path.startswith("\\"):
        path = path.replace("\\", "", 1)

    path = path.replace("\\", "/", int(1e18))

    return path


class LoggerTextEdit(QTextEdit):
    def __init__(self, project):
        QTextEdit.__init__(self, project)

        self.project = project

        self.setReadOnly(True)


class SocketHandler(QtCore.QObject):
    dataReceived = pyqtSignal(str)
    connectionClosed = pyqtSignal()

    def __init__(self, port: int, parent=None):
        QtCore.QObject.__init__(self, parent)

        self.port = port
        self.host = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.host.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.host.bind(("localhost", port))
            self.host.listen(1)
            self.host.setblocking(False)

        except OSError:
            logging.error(f"can't create socket on port {port}")

        self.accept_notifier = QSocketNotifier(self.host.fileno(), QSocketNotifier.Read, self)
        self.accept_notifier.activated.connect(self.accept)

        self.conn = None
        self.addr = None

        self.notifier = None

    def accept(self, fd):
        try:
            self.conn, self.addr = self.host.accept()

            self.conn.setblocking(False)

            self.notifier = QSocketNotifier(self.conn.fileno(), QSocketNotifier.Read, self)
            self.notifier.activated.connect(self.read)

            self.accept_notifier.setEnabled(False)

        except Exception as e:
            print("Accept error:", e)

    def read(self, fd):
        try:
            data = self.conn.recv(1024**2)

            if data:
                self.dataReceived.emit(data.decode().rstrip())

            else:
                self.notifier.setEnabled(False)

                self.conn.close()

                self.connectionClosed.emit()

                print(f"Connection on port {self.port} closed")

        except Exception as e:
            if hasattr(e, "errno") and e.errno == 10054:
                self.notifier.setEnabled(False)

                self.conn.close()

                self.connectionClosed.emit()

            else:
                logging.info("error reading connection:", e)

    def close(self):
        try:
            if self.conn is not None:
                self.conn.close()

            if self.host is not None:
                self.host.close()

        except Exception as e:
            print("Error closing socket:", e)


class GlobalsTable(QTableWidget):
    def __init__(self, parent=None):
        QTableWidget.__init__(self, parent)

        self.setColumnCount(2)

        self.setHorizontalHeaderLabels([translate("Name") + " ", translate("Value")])

        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(20)

        self.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)

    def set(self, data):
        self.setRowCount(0)
        self.setRowCount(len(data))

        for i, (name, value) in enumerate(data):
            self.setItem(i, 0, QtWidgets.QTableWidgetItem(str(name)))
            self.setItem(i, 1, QtWidgets.QTableWidgetItem(str(value)))


class Logger(QDialog):
    logSignal = pyqtSignal(str)

    def __init__(self, project, name: str) -> None:
        super().__init__(project)

        self.project = project
        self.name = name

        self.setWindowTitle(translate(name))
        self.setFixedSize(1000, 625)

        desktop = QtWidgets.QApplication.desktop()
        self.move((desktop.width() - self.width()) // 2, (desktop.height() - self.height() - PLUS) // 2)

        self.objects = {}
        self.init()

        self.logSocket = SocketHandler(SOCKET_ID, parent=self)
        self.logSocket.dataReceived.connect(self.handleLogData)

        self.globalSocket = SocketHandler(SOCKET_GLOBAL_ID, parent=self)
        self.globalSocket.dataReceived.connect(self.handleGlobalData)

        self.logSignal.connect(self.send)

    def init(self) -> None:
        self.objects["empty"] = QtWidgets.QPushButton(parent=self)
        self.objects["empty"].setGeometry(0, 0, 0, 0)

        self.objects["text"] = LoggerTextEdit(self)
        self.objects["text"].setGeometry(10, 10, self.width() - 20 - 220, self.height() - 55)
        self.objects["text"].setTextColor(QtCore.Qt.red)
        self.objects["text"].setFont(FONT)
        self.objects["text"].show()

        self.objects["entry"] = QLineEdit(self)
        self.objects["entry"].setGeometry(10, self.height() - 37, self.width() - 20, 29)
        self.objects["entry"].setStyleSheet(f"background-color: #{'1c1d1f' if SETTINGS['theme'] == 'dark' else 'ffffff'};")
        self.objects["entry"].setFont(FONT)
        self.objects["entry"].show()

        self.objects["globals"] = GlobalsTable(self)
        self.objects["globals"].setGeometry(10 + (self.width() - 20 - 220) + 10, 10, 210, self.height() - 55)
        self.objects["globals"].setStyleSheet(f"background-color: #{'1c1d1f' if SETTINGS['theme'] == 'dark' else 'ffffff'};")
        self.objects["globals"].setFont(FONT)
        self.objects["globals"].show()

    def handleLogData(self, text: str) -> None:
        self.logSignal.emit(text)

    def handleGlobalData(self, text: str) -> None:
        try:
            data = json.loads(text)

        except json.JSONDecodeError:
            return

        self.objects["globals"].set([[value["name"], value["value"]] for key, value in data.items()])

        # print(data)

    def send(self, text: typing.Union[typing.List, str]) -> None:
        text = text.replace("FATAL ERROR", translate("FATAL ERROR"))
        text = text.replace("WARNING", translate("WARNING"))
        text = text.replace("not found key", translate("not found key"))

        self.objects["text"].append(text)

    def closeEvent(self, event):
        try:
            self.logSocket.close()
            self.globalSocket.close()

        except Exception as e:
            print("Error closing sockets:", e)

        event.accept()


class Compile:
    executable_name = "game.exe" if SYSTEM == "Windows" else "game"

    @staticmethod
    def run(project) -> subprocess.Popen | None:
        if Compile.compile(project, executable=False):
            return

        pathProject = Path(PATH_TO_PROJECTS, project.selectProject, "src")
        return subprocess.Popen([sys.executable, "game.py"], cwd=pathProject)

    @staticmethod
    def publish(project) -> bool:
        with zipfile.ZipFile(f"{PATH_TO_PROJECTS}/{project.selectProject}/temp.zip", "w") as zip:
            for root, dirs, files in os.walk(f"{PATH_TO_PROJECTS}/{project.selectProject}/project"):
                for file in files:
                    file_path = os.path.join(root, file)

                    arcname = "project/" + os.path.relpath(file_path, f"{PATH_TO_PROJECTS}/{project.selectProject}/project")

                    zip.write(file_path, arcname)

            zip.write(f"{PATH_TO_PROJECTS}/{project.selectProject}/version.json", "version.json")

        def getLocalIP():
            ips = set()

            hostname = socket.gethostname()

            for info in socket.getaddrinfo(hostname, None):
                ip = info[4][0]

                if ":" in ip:
                    ips.add(ip)

            return list(ips)

        url = "https://ge3.pythonanywhere.com/upload"
        zip = f"{PATH_TO_PROJECTS}/{project.selectProject}/temp.zip"

        headers = {
            "ip": hashlib.sha256(getLocalIP()[0].encode()).hexdigest(),
            "name": project.selectProject
        }

        with open(zip, "rb") as f:
            response = requests.post(url, files={"file": ("test.zip", f, "application/zip")}, headers=headers)

        logging.info(f"status: {response.status_code}, responce: {response.text}")

        os.remove(f"{PATH_TO_PROJECTS}/{project.selectProject}/temp.zip")

    @staticmethod
    def compile(project, executable: bool = True) -> bool:
        project_dir = Path(PATH_TO_PROJECTS, project.selectProject, "project")
        with (project_dir / "project.cfg").open(encoding="utf-8") as file:
            projectSettings = load(file)

        start_scene = projectSettings["values"]["start_scene"]["value"]
        if not start_scene:
            project.dialog.logSignal.emit(translate("ERROR") + ": " + translate("Project start scene is empty"))
            return True

        engine = f"{PATH_TO_PROJECTS}/{project.selectProject}/src/engine"

        if os.path.exists(f"{PATH_TO_PROJECTS}/{project.selectProject}/src"):
            shutil.rmtree(f"{PATH_TO_PROJECTS}/{project.selectProject}/src")

        os.mkdir(f"{PATH_TO_PROJECTS}/{project.selectProject}/src")

        names = {
            "project": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/project.cfg",
            "function": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/functions",
            "assets": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/assets",
            "files": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/files",
            "code": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/code",
            "music": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/music",
            "collision": f"{PATH_TO_PROJECTS}/{project.selectProject}/src/collision.cfg",
        }

        shutil.copytree("engine", engine)

        shutil.copytree(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music", names["music"])
        shutil.copytree(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/functions", names["function"])
        shutil.copytree(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/assets", names["assets"])
        shutil.copytree(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/files", names["files"])
        shutil.copytree(f"src/code", names["code"])

        shutil.copyfile(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/collision.cfg", names["collision"])
        shutil.copyfile(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/project.cfg", names["project"])

        output = f"{PATH_TO_PROJECTS}/{project.selectProject}/src/game.py"

        # LOAD PROGRAMS AND LOCAL VARIABLES

        programs = {}
        locals_variables = {}

        for program in functions.project.getAllProjectPrograms(project, False):
            with open(program, "r", encoding="utf-8") as file:
                programs[getTruePath(program)] = load(file)

                name = getTruePath(program)

                locals_variables[name] = programs[getTruePath(program)]["variables"]

        # LOAD SCENES

        scenes = {}
        objects_variables = {}

        for scene in functions.project.getAllProjectScenes(project, False):
            scene_name = "-".join(Path(scene).relative_to(project_dir).parts)
            scenePath = project_dir / "cache" / f"{scene_name}-setting.json"

            objects = {}

            objects_variables[getTruePath(scene)] = {}

            with open(f"{scene}/objects.scene", "rb") as file:
                objectsInScene = orjson.loads(file.read())

            for name, obj in objectsInScene.items():
                type, variables = functions.main.files.Scene.loadObjectFile(project, name, obj)

                if "sprite" in variables:
                    try:
                        image = pygame.image.load(f"" + variables["sprite"][0])

                        variables["sprite"][0] = variables["sprite"][0].replace(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/", "")

                        if type == "Particle" and variables["sprite"][3] == -1:
                            variables["sprite"][3] = image.get_width()

                        if type == "Particle" and variables["sprite"][4] == -1:
                            variables["sprite"][4] = image.get_height()

                    except FileNotFoundError:
                        pass

                objects[name] = {
                    "type": type,
                    "variables": variables
                }

                objects_variables[getTruePath(scene)][name] = obj["variables"]

            if os.path.exists(scenePath):
                focus = load(open(scenePath, "r", encoding="utf-8"))["Scene"]["focus"]["value"].replace(".objc", "")

            else:
                focus = None

            if focus is None or focus == "":
                project.dialog.send(
                    translate("WARNING") + ": " + translate("Scene") + f" ({scene.replace(SAVE_APPDATA_DIR + '/', '')}) " + translate("name focus object is not defined")
                )

            scenes[getTruePath(scene)] = {
                "objects": objects,
                "focus": focus
            }

        # LOAD OBJECTS AND INTERFACE

        allObjects = {}

        for obj in functions.project.getAllProjectObjects(project, False) + functions.project.getAllProjectInterface(project, False):
            if obj.endswith(".txt"):
                continue

            type, variables, vars = functions.main.files.Scene.loadObjectFileFull(project, -1, load(open(obj, "r", encoding="utf-8")))

            if "sprite" in variables:
                variables["sprite"][0] = variables["sprite"][0].replace(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/", "")

            name = obj
            name = name.replace(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/objects/", "")
            name = name.replace(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/ui/", "")

            allObjects[name] = {
                "type": type,
                "variables": variables,
                "vars": vars
            }

        # PROJECT SCENES NAMES

        sceneFullNames = functions.project.getAllProjectScenes(project, False)
        sceneNames = [re.sub("%.*?%", "", element) for element in functions.project.getAllProjectScenes(project, True)]

        projectSceneNames = {}

        for i in range(len(sceneNames)):
            projectSceneNames[sceneNames[i]] = getTruePath(sceneFullNames[i])

        # LOAD MUSIC PATHS

        allMusic = {}

        queue = os.listdir(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music/")

        while queue:
            path = queue.pop(0)

            if os.path.isdir(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music/{path}"):
                for element in os.listdir(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music/{path}"):
                    queue.append(element)

            if os.path.isfile(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music/{path}") and path[path.rfind(".") + 1:] in MUSIC_FORMATES:
                allMusic[f"{PATH_TO_PROJECTS}/{project.selectProject}/project/music/{path}".replace(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/", "")] = f"projects/{project.selectProject}/project/music/{path}".replace(f"projects/{project.selectProject}/project/", "")

        # CAN RUN PROJECT

        projectSettingsStandard = projectSettings
        projectSettings = functions.main.files.Config.get(projectSettings)

        if not any([scene == getTruePath(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/" + projectSettings["start_scene"]) for scene in scenes.keys()]):
            project.dialog.logSignal.emit(
                translate("ERROR") + ": " + translate("project start scene is not found") + "\n"
            )

            project.dialog.logSignal.emit(
                translate("LOG") + ": " + translate("can not run project")
            )

            return True

        # MAKE PROJECT

        useProjectSettings = dict(projectSettings)
        useProjectSettings["start_scene"] = getTruePath(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/" + useProjectSettings["start_scene"])

        program = PROGRAM

        program = program.replace("%SOCKET_ID%", str(SOCKET_ID))
        program = program.replace("%SOCKET_GLOBAL_ID%", str(SOCKET_GLOBAL_ID))

        program = program.replace("%PROJECT_GLOBAL_VARIABLES%", str(projectSettingsStandard["variables"]))
        program = program.replace("%PROJECT_LOCAL_VARIABLES%", str(locals_variables))
        program = program.replace("%PROJECT_OBJECTS_VARIABLES%", str(objects_variables))

        program = program.replace("%PROJECT_SETTINGS%", str(useProjectSettings))
        program = program.replace("%PROJECT_PROGRAMS%", str(programs))
        program = program.replace("%PROJECT_SCENES%", str(scenes))
        program = program.replace("%PROJECT_OBJECTS%", str(allObjects))
        program = program.replace("%PROJECT_MUSIC%", str(allMusic))

        program = program.replace("%PROJECT_SCENE_NAMES%", str(projectSceneNames))

        program = program.replace("%ENGINE_VERSION%", str(load(open("src/files/version.json", encoding="utf-8"))["version"]))

        program = program.replace("%COMPILER%", str(open("src/code/compiler.py", "r", encoding="utf-8").read()))

        program = program.replace("%DEBUG%", str(DEVELOP))

        with open(output, "w", encoding="utf-8") as file:
            file.write(program)

        try:
            project.dialog.logSignal.emit(
                translate("LOG") + ": " + translate("the project has been successfully created")
            )

        except AttributeError:
            pass

        if executable:
            try:
                project.dialog.logSignal.emit(
                    translate("LOG") + ": " + translate("compiling...")
                )

            except AttributeError:
                pass

            pathProject = project_dir.parent / "src"
            command = [
                sys.executable, "-m", "PyInstaller", "--onefile", "--windowed", "--noconfirm",
                "--distpath", "dist", "--workpath", "build", "--specpath", ".", "game.py",
            ]
            logging.info("command for compiling: %s", command)
            result = subprocess.run(command, cwd=pathProject, capture_output=True, text=True, errors="replace")
            project.dialog.logSignal.emit(result.stdout)
            project.dialog.logSignal.emit(result.stderr)

            if result.returncode:
                project.dialog.logSignal.emit(f"{translate('ERROR')}: PyInstaller ({result.returncode})")
                return True

            shutil.copy2(pathProject / "dist" / Compile.executable_name, pathProject / Compile.executable_name)

            try:
                project.dialog.logSignal.emit(
                    translate("LOG") + ": " + translate("the project has been successfully compile")
                )

            except AttributeError:
                pass

        return False

    @staticmethod
    def compileAndRun(project) -> None:
        if Compile.compile(project):
            return

        path = Path(PATH_TO_PROJECTS, project.selectProject, "src")
        subprocess.Popen([path / Compile.executable_name], cwd=path)

    @staticmethod
    def saveProject(project) -> None:
        if Compile.compile(project, executable=False):
            return


        with open(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/project.cfg", "r", encoding="utf-8") as file:
            projectSettings = load(file)

        path = f"{PATH_TO_PROJECTS}/{project.selectProject}"

        if SYSTEM == "Windows":
            folder = QFileDialog.getExistingDirectory(project, translate("Choose path"), "/home")

        else:
            folder = QFileDialog.getExistingDirectory(None, translate("Choose path"), "/")

        name = projectSettings["values"]["name"]["value"]
        index = None

        if not folder:
            project.dialog.logSignal.emit(
                translate("LOG") + ": " + translate("the path to save the project is not selected")
            )

            return

        while os.path.exists(f"{folder}/{name}" if index is None else f"{folder}/{name} ({index})"):
            if index is None:
                index = 1

            index += 1

        shutil.copytree(path, f"{folder}/{name}" if index is None else f"{folder}/{name} ({index})")

        project.dialog.logSignal.emit(
            translate("LOG") + ": " + translate("project save") + " " + (f"({name} ({index}))" if index is not None else f"({name})")
        )

    @staticmethod
    def saveExecutableProject(project, folder: str = None) -> None:
        if not folder or Compile.compile(project):
            return

        with open(f"{PATH_TO_PROJECTS}/{project.selectProject}/project/project.cfg", "r", encoding="utf-8") as file:
            projectSettings = load(file)

        path = f"{PATH_TO_PROJECTS}/{project.selectProject}/src"

        loads = ["functions", "assets", "engine", "files", "code", "music", "cache", "game.py", Compile.executable_name, "collision.cfg"]

        name = projectSettings["values"]["name"]["value"]
        index = None

        while os.path.exists(f"{folder}/{name}" if index is None else f"{folder}/{name} ({index})"):
            if index is None:
                index = 1

            index += 1

        name = f"{folder}/{name}" if index is None else f"{folder}/{name} ({index})"

        os.mkdir(name)

        for item in loads:
            var = f"{path}/{item}"

            if os.path.exists(var):
                if os.path.isfile(var):
                    shutil.copy2(var, f"{name}/{item}")

                else:
                    shutil.copytree(var, f"{name}/{item}")

        project.dialog.logSignal.emit(
            translate("LOG") + ": " + translate("project save")
        )


def logger(project, name) -> None:
    try:
        project.dialog.close()

    except BaseException:
        pass

    project.dialog = Logger(project, name)
    project.dialog.show()


def start_operation(project, title, operation, *args, background=True) -> None:
    if project.compiling:
        return

    def execute():
        try:
            operation(project, *args)
        except Exception as error:
            logging.exception("Project operation failed")
            project.dialog.logSignal.emit(f"{translate('ERROR')}: {error}")
        finally:
            project.compiling = False

    logger(project, title)
    project.compiling = True
    if background:
        threading.Thread(target=execute).start()
    else:
        execute()


def run(project) -> None:
    start_operation(project, "Run", Compile.run)


def publish(project) -> None:
    msg = QMessageBox()
    msg.setIcon(QMessageBox.Information)
    msg.setText(translate("Publish project on the site?"))
    msg.setWindowTitle(translate("Publish"))
    msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)

    result = msg.exec_()

    if result == QMessageBox.Yes:
        thr = threading.Thread(target=lambda: Compile.publish(project))
        thr.start()


def compile(project) -> None:
    start_operation(project, "Compiling", Compile.compile)


def compileAndRun(project) -> None:
    start_operation(project, "Compiling", Compile.compileAndRun)


def saveProject(project) -> None:
    start_operation(project, "Creating", Compile.saveProject, background=False)


def saveExecutableProject(project) -> None:
    if project.compiling:
        return

    folder = QFileDialog.getExistingDirectory(None, translate("Choose path"), f"{os.getenv('USERPROFILE')}/Desktop") if SYSTEM == "Windows" else QFileDialog.getExistingDirectory(None, translate("Choose path"), "/")
    if folder:
        start_operation(project, "Compiling", Compile.saveExecutableProject, folder)
