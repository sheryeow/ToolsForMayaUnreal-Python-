#Exporting Animation from Maya

#import Maya Module
import maya.cmds as cmds
import maya.mel as mel

#import standard module
import os

#import Ui creation module
from PySide6 import QtWidgets

############# UI Window #############

class AnimExporterWindow(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Animation Exporter to Unreal")
        self.setMinimumSize(200, 400)

        #Main Layout
        self.main_layout = QtWidgets.QVBoxLayout(self)
        
        #explaination dialog
        explain_text = QtWidgets.QLabel("This program will export the animation from rig to Unreal, without going through the manual process.")
        explain_text.setWordWrap(True)        
        self.main_layout.addWidget(explain_text)

        #set export directory
        scene = cmds.file(q=True, sceneName=True)
        self.export_dir = os.path.dirname(scene) if scene else(cmds.workspace(q=True, rd=True)or "")

        dir_row = QtWidgets.QHBoxLayout()
        self.dir_field = QtWidgets.QLineEdit(self.export_dir)
        self.dir_field.setReadOnly(True) #this only shows where is the final location but not to allow user to type and change it
        self.dir_field.setPlaceholderText("No Directory Chosen")
        dir_row.addWidget(self.dir_field)

        self.btn_change_dir =QtWidgets.QPushButton("Change Directory")
        self.btn_change_dir.clicked.connect(self.on_change_dir)
        dir_row.addWidget(self.btn_change_dir)
        self.main_layout.addLayout(dir_row)

        #output file name
        name_row = QtWidgets.QHBoxLayout()
        name_row.addWidget(QtWidgets.QLabel("File name"))
        self.name_field = QtWidgets.QLineEdit("anim")
        name_row.addWidget(self.name_field)
        self.main_layout.addLayout(name_row)
        #Export button
        anim_export_group = QtWidgets.QGroupBox("Click to export")
        self.btn_export = QtWidgets.QPushButton("Export Animation")
        self.btn_export.setToolTip("Bakes the selected rig and writes into an FBX file into the directory selected above")
        group_layout = QtWidgets.QVBoxLayout(anim_export_group)
        group_layout.addWidget(self.btn_export)
        self.main_layout.addWidget(anim_export_group)
        self.btn_export.clicked.connect(self.on_export)

        #status update line
        self.status = QtWidgets.QLabel("")
        self.status.setWordWrap(True)
        self.main_layout.addWidget(self.status)

    ######### UI Functions ############
    def on_change_dir(self):
        result = cmds.fileDialog2(
            fm=3,
            dialogStyle=2,
            caption="Select FBX export folder",
            okCaption="Use this folder",
        )
        if not result:
            return 
        self.export_dir=result[0]
        self.dir_field.setText(self.export_dir)
        self.status.setText("")

    def on_export(self):
        if not self.export_dir:
            cmds.warning("Choose export directory first")
            return
        name = self.name_field.text().strip()
        if not name:
            cmds.warning("Enter a file name")
            return
        if not os.path.isdir(self.export_dir):
            cmds.warning(f"Export directory does not exist: {self.export_dir}")
            return
        selection = cmds.ls(selection=True, long=True)
        if not selection:
            cmds.warning("Select the root joint of the rig you want to export")
            return
        root = selection[0]
        if cmds.nodeType(root) != "joint" and not cmds.listRelatives(root, ad=True, type="joint"):
            cmds.warning(f"{root} is not a joint hierachy")
            return
        fbx_output = os.path.join(self.export_dir, name + ".fbx")

        try:
            export_anim_to_unreal(fbx_output, root)
        except Exception as exc:
            self.status.setText(f"Export failed: {exc}")
            cmds.warning(f"Export failed: {exc}")
            return
        self.status.setText(f"Exported {fbx_output}")
        cmds.inViewMessage(amg=f"FBX written: <hl>(os.path.basename{fbx_output}</hl>",
                           pos="botCenter", fade=True)

############# Helper Function #############

def getFBXPlug(name):
    # check if fbx plugin support -q(query)
    try:
        return mel.eval(f"{name} -q;")
    except Exception:
        return None

def keytime(nodes):
    times = []
    for node in nodes:
        try:
            t = cmds.keyframe(node, q=True, timeChange=True)
        except Exception:
            continue
        if t:
            times.extend(t)
    return times

def get_anim_range(nodes,start_frame=None,end_frame=None):
    if start_frame is not None and end_frame is not None:
        return int(start_frame), int(end_frame)
    times = keytime(nodes)
    if not times:
        lo = cmds.playbackOptions(q=True, minTime=True)
        hi = cmds.playbackOptions(q=True, maxTime=True)
        if hi <= lo:
            raise RuntimeError("Nothing is animated and the timeline range is empty")
        times = [lo, hi]
    return int(min(times)),int(max(times))

def get_rig_top(node):
    """Top-most transform above node - normally the group holding joints + controls."""
    parent = cmds.listRelatives(node, parent=True, fullPath=True)
    while parent:
        node = parent[0]
        parent = cmds.listRelatives(node, parent=True, fullPath=True)
    return node

############# Exporting Function #############

def export_anim_to_unreal(fbx_output, target_skeleton, start_frame=None, end_frame=None):
    #get timing based on the actual keyframes that has been used and check if there's any animation beforehand
    nodes = [target_skeleton] + (cmds.listRelatives(duplicated_root, ad=True, fullPath=True) or [])
    start_frame, end_frame = get_anim_range(nodes, start_frame, end_frame)
    
    #duplicate so its non destructive 
    duplicated_root = cmds.duplicate(get_rig_top(target_skeleton))[0]

    def _parent(n):
        p = cmds.listRelatives(n, parent=True, fullPath=True)
        return p[0] if p else None

    def _joints():
        return [n for n in cmds.listRelatives(duplicated_root, ad=True, fullPath=True) or []
                if cmds.objExists(n) and cmds.nodeType(n) == "joint"]

    cmds.select(duplicated_root, hi=True)

    cmds.bakeResults(
        simulation=True, 
        t=(start_frame, end_frame), 
        sampleBy=1, 
        disableImplicitControl=True, 
        preserveOutsideKeys=True, 
        sparseAnimCurveBake=False, 
        removeBakedAttributeFromLayer=False, 
        removeBakedAnimFromLayer=False, 
        bakeOnOverrideLayer=False, 
        minimizeRotation=True, 
        controlPoints=False, 
        shape=True
    )
    dup_joints = _joints()
    if not dup_joints:
        raise RuntimeError(f"No joints under {duplicated_root}")
    if not any(keytime([j]) for j in dup_joints):
        raise RuntimeError(
            f"Bake produced no curves on {target_skeleton}; the duplicate was never driven. "
            f"The controllers/IK are probably outside {duplicated_root}."
            )

    # clean non joint nodes like constraint and stuff
    all_the_nodes = cmds.listRelatives(duplicated_root, ad=True, fullPath=True) or []
    for node in all_the_nodes:
        if not cmds.objExists(node):
            continue
        if cmds.listRelatives(node, ad=True, type="joint"):
            continue
        cmds.delete(node)
    export_roots = [j for j in _joints()
                    if _parent(j) is None or cmds.nodeType(_parent(j)) != "joint"]
    if not export_roots:
        raise RuntimeError("No joints left to export.")

    # save current fbx export setting to implement it back later
    # check if fbx plugin is loaded or not
    if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
        cmds.loadPlugin("fbxmaya",quiet=True)

    settings = {
        "FBXExportBakeComplexAnimation": "false",
        "FBXExportConstraints": "false",
        "FBXExportInputConnections": "false",
        "FBXExportApplyConstantKeyReducer": "false",
        "FBXExportSkins": "false",                     
        "FBXExportShapes": "false",
    }

    old_settings = {name: getFBXPlug(name) for name in settings}
    old_ver = getFBXPlug("FBXExportFileVersion")
    try:
        for name, value in settings.items():
            mel.eval(f"{name} -v {value};")
        mel.eval('FBXExportFileVersion "FBX201400";') #FBX version can be change, but assumed that 2014 is the version to go
        
    # fbx export command
        cmds.select(duplicated_root, hi=True)
        cmds.file(fbx_output, force=True, type="FBX export", exportSelected=True)

    finally:
        for name, value in old_settings.items():
            if value is not None:
                mel.eval(f"{name} -v {value};")
        if old_ver:
            mel.eval(f'FBXExportFileVersion "{old_ver}";')
    #clean up the scene
        if cmds.objExists(duplicated_root):
            cmds.delete(duplicated_root)
        print("Baked and Exported")

################ UI Entry ########################
_win = None

def show():
    """Open the exporter window, replace if its already opened"""
    global _win
    if _win is not None:
        try:
            _win.close()
            _win.deleteLater()
        except RuntimeError: #closed by maya, so there's no need to close it again.
            pass

    _win = AnimExporterWindow()
    _win.show()

if __name__ == "__main__":
    show()