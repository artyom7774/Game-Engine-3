from PyQt5.Qt import QIcon
from PyQt5.QtCore import QMimeData, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QApplication

from src.modules.dialogs import CreateDir, CreateScene, CreateFunction, CreateFile, RenameObject, CreateObject, CreateText, CreateButton

from src.modules.functions.project import projectTreeGetPath, projectTreeGetFilePath, getColor, projectTreeInit

from src.variables import *

import shutil
import os
import re


def createDir(project) -> None:
    project.dialog = CreateDir(project, parent=project)
    project.dialog.exec_()


def createScene(project) -> None:
    project.dialog = CreateScene(project, parent=project)
    project.dialog.exec_()


def createFunction(project) -> None:
    project.dialog = CreateFunction(project, parent=project)
    project.dialog.exec_()


def createFile(project) -> None:
    project.dialog = CreateFile(project, parent=project)
    project.dialog.exec_()


def createObject(project) -> None:
    project.dialog = CreateObject(project, parent=project)
    project.dialog.exec_()


def createText(project) -> None:
    project.dialog = CreateText(project, parent=project)
    project.dialog.exec_()


def createButton(project) -> None:
    project.dialog = CreateButton(project, parent=project)
    project.dialog.exec_()


def open(project, path: str = None) -> None:
    update = True

    if path is None:
        path = projectTreeGetFilePath(projectTreeGetPath(project.objects["tree_project"].selectedItems()[0]))

    else:
        update = False

    if os.path.isdir(path) and path.find("%scene%") == -1:
        return

    if any([path.endswith(element) for element in DONT_OPEN_FORMATES]):
        MessageBox.imposiable("Can't open this file")

        project.objects["tab_file_bar"].updateSelectFile()

        return

    icon = (getColor("scene") if path.find("%scene%") != -1 else getColor("dir")) if os.path.isdir(path) else (getColor(path[path.rfind(".") + 1:]) if path[path.rfind(".") + 1:] in SPRITES else getColor("file"))

    if update:
        project.objects["tab_file_bar"].add(path, re.sub("%.*?%", "", path[path.rfind("/") + 1:]), QIcon(icon))

    project.selectFile = path

    project.init()


def rename(project) -> None:
    project.dialog = RenameObject(project, parent=project)
    project.dialog.exec_()


def remove(project) -> None:
    path = projectTreeGetFilePath(projectTreeGetPath(project.objects["tree_project"].selectedItems()[0]))

    if path == project.selectFile:
        project.selectFile = ""

    if any([element["name"] == path for element in project.objects["tab_file_bar"].objects]):
        project.objects["tab_file_bar"].remove(path)

    # DELETE

    if os.path.isfile(path):
        os.remove(path)

    else:
        shutil.rmtree(path)

    project.init()


def copy(project) -> None:
    path = projectTreeGetFilePath(projectTreeGetPath(project.objects["tree_project"].selectedItems()[0]))

    local_path = os.path.abspath(path)
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(local_path)])
    data.setText(local_path)
    QApplication.clipboard().setMimeData(data)


def paste(project) -> None:
    def createCopyFile(path) -> str:
        base, ext = os.path.splitext(path)
        index = 1

        while True:
            candidate = f"{base} ({index}){ext}"

            if not os.path.exists(candidate):
                return candidate

            index += 1

    data = QApplication.clipboard().mimeData()
    src = None
    if data is not None:
        src = next((url.toLocalFile() for url in data.urls() if url.isLocalFile()), data.text().strip())

    if not src or not os.path.exists(src):
        MessageBox.imposiable("copy is not found")

        return

    path = os.path.join(
        projectTreeGetFilePath(projectTreeGetPath(project.objects["tree_project"].selectedItems()[0])),
        os.path.basename(src)
    )

    if os.path.isfile(src):
        try:
            if not os.path.exists(path):
                shutil.copyfile(src, path)

            else:
                shutil.copyfile(src, createCopyFile(path))

        except shutil.SameFileError:
            shutil.copyfile(src, createCopyFile(path))

        except BaseException as e:
            MessageBox.imposiable(e)
    else:
        try:
            if not os.path.exists(path):
                shutil.copytree(src, path)

            else:
                shutil.copytree(src, createCopyFile(path))

        except shutil.SameFileError:
            shutil.copytree(src, createCopyFile(path))

        except RecursionError:
            MessageBox.imposiable("The target directory is inside the source directory")
            shutil.rmtree(path)

        except BaseException as e:
            MessageBox.imposiable(e)

    projectTreeInit()


def openDirectory(project) -> None:
    path = projectTreeGetFilePath(projectTreeGetPath(project.objects["tree_project"].selectedItems()[0]))

    QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(path)))
