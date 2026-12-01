#import Maya Module
import maya.cmds as cmds
from functools import wraps
from contextlib import contextmanager

#import core.py 
try:
    from . import core as core
except ImportError:
    import core as core

#import os
import os

######################## Checker Functions ###########################

def check_ngon(obj):
     with core.selection_guard():
          cmds.select(obj, replace=True)
          cmds.polySelectConstraint(mode=3,type=0x0008, size=3)
          cmds.polySelectConstraint(mode=0)    
          n_gon = cmds.ls(selection=True, flatten=True)
          if n_gon:
               print(f"Error: {obj} has {len(n_gon)} n-gons to be fixed.")
               return n_gon
          print(f"All good, there are no n_gons in {obj}!")
          return None

def check_transform(mesh, tolerance=1e-4, strict=False):
     #check mesh itself and group
     node = core.as_transform(mesh)
     #categorize to error(fatal), warning(not fatal)
     errors, warnings = [], []

     while node :
          scale = cmds.getAttr(node + ".scale")[0]
          translate = cmds.getAttr(node + ".translate")[0]
          rotation = cmds.getAttr(node + ".rotate")[0]

          if any(abs(s- 1.0) > tolerance for s in scale):
               errors.append(f"{node}: scale {scale}")
          if any(abs(t) > tolerance for t in translate):
               (errors if strict else warnings).append(f"{node}: translate {translate}")
          if any(abs(r) > tolerance for r in rotation):
               (errors if strict else warnings).append(f"{node}: rotation {rotation}")

          parent = cmds.listRelatives(node, parent=True) or []
          node = parent[0] if parent else None

     return errors, warnings

def rotation_to_orient(jnts=None):
     #this doesnt add the rotation to orient but zero it out based on the root of the joint
     #you will need to do a orient joint under the joint menu, wondering if putting that to this script is a good idea
     if jnts is None:
        jnts = cmds.ls(selection=True, dag=True, type='joint')
     elif isinstance(jnts, str):
          jnts = [jnts] 
     if not jnts:
          cmds.warning("Nothing is selected.")
          return
     
     skinned = sorted({j for j in jnts if cmds.listConnections(j, type="skinCluster")})
     if skinned:
          raise RuntimeError(
               f"Cannot bake joint rotation: {len(skinned)} joint(s) already have skin attached "
               f"({', '.join(skinned[:5])}). Bake before binding, or detach the skin first. "
               "If you are past the point of rigging, this is the wrong tool."
          )
     with core.maya_undo_chunk("Bake joint rotation to orientation"):
          for jnt in jnts:
               cmds.makeIdentity(jnt, apply=True, rotate=True)
               print(f"Bake rotation into joint for: {jnt}")
     return jnts
          

def check_namespace(selection=None, marker=":"):
     #for unity, if the namespace contains a : in the name, sometimes it might break the C# coding thus this is a check only if user select unity as the engine to be exported to
     #This code will have to provide an option for the user to strip of the namespace if the user select yes.
    selection = selection if selection is not None else cmds.ls(selection=True, dag=True, type='mesh')
    if not selection:
        cmds.warning("Nothing is selected.")
        return []
    warnings, seen = [], set()

    for obj in selection:
        try:
          node = core.as_transform(obj)
        except Exception:
          continue
        while node:
          if marker in node and node not in seen:
             seen.add(node)
             warnings.append(f"{node}: '{marker}' in name")
          parents = cmds.listRelatives(node, parent=True) or []
          node = parents[0] if parents else None
     
    return warnings

######################## Consolidated Functions ###########################

def pre_export_validation(objects=None, strict=False, engine=None):
    if objects is None:
         objects = cmds.ls(selection=True, dag=True, type='mesh')
    if not objects:
        cmds.warning("Nothing is selected.")
        return False
        # create list to append for issues
    errors, warnings = [], []

    # Check for selection if it is a mesh
    for obj in objects:
        try:
          ngons = check_ngon(obj) or []
          if ngons:
               errors.append(f"{obj}: {len(ngons)} n-gons face(s)")
        
          obj_errors, obj_warnings = check_transform(obj, strict=strict)
          errors += obj_errors
          warnings += obj_warnings

        except Exception as exc:
            errors.append(f"{obj}: could not be checked ({type(exc).__name__}: {exc})")
    
    if engine == "unity":
        (errors if strict else warnings).extend(check_namespace(objects))

    for msg in warnings:
        cmds.warning("Warning: " + msg)
    for msg in errors:
        cmds.warning("Error: " + msg)
          
    if errors:
         cmds.warning(f"{len(errors)} error(s), {len(warnings)} warning(s). Fix before exporting.")
         return False
    if warnings:
        cmds.warning(f"Validation passed with {len(warnings)} warning(s).")

    print("Pre-export Validation executed.")
    return True

######################## Exportation Functions ###########################

def _write_fbx(path, objects):
    """for testing purpose/ auditing purposes. do not call unless necessary."""
    if not path.lower().endswith(".fbx"):
        path += ".fbx"
    folder = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(folder):
        cmds.warning(f"Export folder does not exist: {folder}")
        return None
    cmds.loadPlugin("fbxmaya", quiet=True)
    with core.selection_guard():
        cmds.select(objects, replace=True)
        cmds.file(path, force=True, options="v=0;", type="FBX export", exportSelected=True)
    print(f"Exported to {path}")
    return path

def export_files(pairs, force=False, strict=False):
    objects = [obj for _, objs in pairs for obj in objs]
    if not objects:
        cmds.warning("Nothing to export.")
        return []

    if not force and not pre_export_validation(objects, strict=strict):
        cmds.warning("Export blocked - fix the issues above (or pass force=True).")
        return []

    for path, _ in pairs:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    return [written for written in (_write_fbx(path, objs) for path, objs in pairs) if written]

def export_selected_fbx(path, force=False, strict=False, objects=None):
    if objects is None:
        objects = cmds.ls(selection=True, dag=True, type="mesh")
    written = export_files([(path, objects)], force=force, strict=strict)
    return written[0] if written else None

def export_lod_files(lods, folder, force=False, strict=False):
    if not lods:
        cmds.warning("No LOD meshes to export.")
        return []
    base = core.base_name(lods[0])
    pairs = [(os.path.join(folder, f"{base}_LOD{index}.fbx"), [lod])
             for index, lod in enumerate(lods)]
    return export_files(pairs, force=force, strict=strict)