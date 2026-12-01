#lod generator in maya

#import Maya Module
import maya.cmds as cmds

#import core.py 
try:
    from . import core as core
except ImportError:
    import core as core

######################## Variables Building ###########################

mobile_present = {"LOD1":0.5, "LOD2":0.25}
pc_present = {"LOD1":0.6, "LOD2":0.30, "LOD3":0.15}

######################## Main Functions ###########################

def lod_generator(mesh, present, min_faces=1000, group=False):
    mesh = core.as_transform(mesh)
    base = core.base_name(mesh)
    face_count = cmds.polyEvaluate(mesh, face=True)
    if face_count <= min_faces:
        print("Asset is below optimization threshold.")
        return []            
    with core.maya_undo_chunk("Generate LODs"):    
        lods = [mesh]
        for index, (level, keep) in enumerate(present.items(), start=1):
            lod = cmds.duplicate(mesh, name=f"{mesh}_{level}")[0]
            cmds.polyReduce(lod, percentage=(1 - keep) * 100)
            lods.append(lod)
        
        if group:
            lod_node = cmds.createNode("lodGroup", name = base + "_LOD_GRP")
            for lod in lods:
                cmds.parent(lod, lod_node)
        print(f"Created {len(lods)} LOD meshes for {base}.")
    return lods
