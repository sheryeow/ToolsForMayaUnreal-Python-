import importlib

#import maya ui 
import maya.OpenMayaUI as omui
from PySide6 import QtWidgets #Runtime Error
from shiboken6 import wrapInstance

# Import your sub-modules
from . import Retargeting_lib
from . import Retargeting_UI

# This allows you to update code and see changes without restarting Maya
importlib.reload(Retargeting_lib)
importlib.reload(Retargeting_UI)

def maya_main_window():
    pointer = omui.MQtUtil.mainWindow()
    if not pointer:
         return None
    return wrapInstance(int(pointer), QtWidgets.QWidget)

WINDOW_NAME = "RetargetToolWindow"


def _find_existing():
    app = QtWidgets.QApplication.instance()
    if app is None:
        return None
    for widget in app.topLevelWidgets():
        if widget.objectName() == WINDOW_NAME:
            return widget
    return None


def show_window():
    previous = _find_existing()
    if previous is not None:
        previous.close()
        previous.deleteLater()

    window = Retargeting_UI.RetargeterWindow(maya_main_window())
    window.show()
    return window
