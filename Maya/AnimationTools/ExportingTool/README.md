# Animation Exporter (Maya -> Unreal)

`ExportTool.py` is a small Maya tool that bakes a rig's skeleton and writes an animation-only FBX for Unreal. 

## What it does

1. Finds the animation range.
2. Bakes the selected skeleton in place (`bakeResults`).
3. Writes an FBX of the baked skeleton to the chosen folder.

## Requirements

- Maya 2024 or newer (the UI uses PySide6)
- The `fbxmaya` plugin (loaded automatically if it is not already)

## How to Run

From the Maya Script Editor, or from a shelf button:

```python
import sys
sys.path.append(r"D:\PythonOwnProject\Animation\ExportingTool")
import ExportTool
ExportTool.show()
```

The window is reused if it is already open, so pressing the shelf button twice does not stack dialogs.

## How to use

1. **Select the root joint of the skin skeleton** - the skeleton the mesh is skinned to
2. **Change Directory** - defaults to the folder of the current scene.
3. **File name** - becomes the `.fbx` file name (one clip per export).
4. **Export Animation**.

## Limitations

- One clip per export, one take per FBX.
- The frame range has no UI field; it comes from the keys or the timeline.
- No root-motion extraction, no retargeting - this tool only bakes and exports.
- FBX version is hard-coded to 2014.

