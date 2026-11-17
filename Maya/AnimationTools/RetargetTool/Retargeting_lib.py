#this is a code to do animation retargeting.
#things left to do. option to ctrl z(import from mayaUtility) 

import maya.cmds as cmds

import os
import json

# create function to import json file for both target and parent. file needs to be explicitly containing the controller name. If no name, pop up window for user to link based on both mocap and end rig.
def parse_json_file(file_path):
    """Reads a JSON file and returns a list of names."""
    with open(file_path, 'r', encoding="utf-8") as f:
        data = json.load(f)

        # If JSON is a list: ["joint1", "joint2"]
    if not isinstance(data, dict):
        raise ValueError("Template must be a JSON object mapping source to target")
    
    return data     
def save_json_file(data, folder, filename):
    # grab table target column and then save it into a json file
    if not os.path.isdir(folder):
        raise ValueError(f"Not a folder: {folder}")
    
    if not filename.lower().endswith(".json"):
        filename += ".json"

    export_path = os.path.join(folder, filename)
    with open(export_path, 'w', encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    return export_path

def click_target():
    """Return the first selected node name, or None if the selection is empty."""
    sel = cmds.ls(sl=True) or []
    return sel[0] if sel else None

def apply_retarget(mapping_pairs,offset_source=True):
    """
    take one instance in each json file and create pairing between them. creates constraints in Maya based on the pairing. (joint1, controller1)
    """
    temp_constraints = []
    skipped = []
    ROOT_WORDS = {"root", "rootx", "hips", "pelvis"}
    
    for source, target in mapping_pairs:
        if cmds.objExists(source) and cmds.objExists(target):
            short = target.split(":")[-1].lower()
            first_word = short.split("_")[0]
            try:
                if first_word in ROOT_WORDS:
                    const = cmds.parentConstraint(source, target, mo=offset_source)[0]
                else:
                    const = cmds.orientConstraint(source, target, mo=offset_source)[0]
                temp_constraints.append(const)
            except RuntimeError as exc:
                skipped.append((source, target, f"constraint failed: {exc}"))
                continue
        else:
            missing = [n for n in (source, target) if not cmds.objExists(n)]
            skipped.append((source, target, ','.join(missing)))
    
    return temp_constraints, skipped


# create function to get list of json file in a specific directory so that dropdown box could read it and load it on the UI
def get_list_file(directory_path):
    """Reads a directory and return list of json file onto dropdown box"""
    if not os.path.exists(directory_path):
        cmds.warning(f"No file in: {directory_path}")
        return []
    # list the stuff and fliter out non json file
    file_listed = os.listdir(directory_path)
    json_files = [f for f in file_listed if f.endswith(".json")]
    return json_files


def remove_constraint(node):
    """delete the animation constraint node function"""
    animNode = [c for c in node or [] if cmds.objExists(c)]
    if animNode:
        cmds.delete(animNode)

def delete_obj(node):
    """delete scene obj."""
    objNode = [obj for obj in node or [] if cmds.objExists(obj)]
    if objNode:
        cmds.delete(objNode)

def bake_anim(tgt):
    # get timeline range
    nodes = [n for n in tgt if cmds.objExists(n)]
    if nodes:
        start = cmds.playbackOptions(q=True, minTime=True)
        end = cmds.playbackOptions(q=True, maxTime=True)

        cmds.bakeResults(nodes, time=(start, end), simulation=True)
    else:
        raise ValueError("Nothing to bake: no target in the table exists in the scene.")
