import contextlib
import maya.cmds as cmds

### Helper Functions for all utilities tools under this folder ###

@contextlib.contextmanager
def selection_guard():
    saved = cmds.ls(selection=True) or []
    try:
        yield saved
    finally:
        if saved:
            cmds.select(saved, replace=True)
        else:
            cmds.select(clear=True)

@contextlib.contextmanager
def maya_undo_chunk(chunk_name="Script Execution"):
    """Context manager to wrap any block of code inside a single Maya undo chunk."""
    cmds.undoInfo(openChunk=True, chunkName=chunk_name)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)

def as_transform(obj):
    if cmds.objectType(obj) == "transform":
        return cmds.ls(obj, long=False)[0]
    parents = cmds.listRelatives(obj, parent=True) or []
    if not parents:
        raise ValueError(f"{obj} has no transform parent")
    return parents[0]

def as_shape(obj):
    if cmds.objectType(obj) != "transform":
        return obj
    shapes = cmds.listRelatives(obj, shapes=True, type="mesh") or []
    if not shapes:
        raise ValueError(f"{obj} has no mesh shape")
    return shapes[0]

def base_name(obj):
    short = obj.rsplit("|", 1)[-1]
    return short.rsplit(":", 1)[-1]