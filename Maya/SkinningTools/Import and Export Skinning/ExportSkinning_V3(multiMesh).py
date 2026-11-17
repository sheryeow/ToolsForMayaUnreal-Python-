# Import Maya Module
import maya.cmds as cmds
import maya.api.OpenMaya as om
import maya.api.OpenMayaAnim as omAnim

# Import Standard Module
import os
import json

############# Helper Function #############
def get_skin_context(shape):
    history = cmds.listHistory(shape) or []
    skins = cmds.ls(history, type='skinCluster')

    if len(skins) != 1:
        cmds.warning(f"Expect one skincluster on {shape}, found {len(skins)}. ")
        return None


    sel = om.MSelectionList()
    sel.add(shape)
    dag = sel.getDagPath(0)
    
    sel = om.MSelectionList()
    sel.add(skins[0])
    skin_obj = sel.getDependNode(0)

    return {
        "shape": shape,
        "dag": dag,
        "skin": skins[0],
        "skin_fn": omAnim.MFnSkinCluster(skin_obj),
        "num_verts": om.MFnMesh(dag).numVertices,
    }

def build_multimesh_payload(shape):
    ctx = get_skin_context(shape)

    if not ctx:
        return None
    dag_path = ctx["dag"] # the exact path
    obj_skin = ctx["skin_fn"] # the skincluster
    num_verts = ctx["num_verts"] # number of verts in the mesh on the dag path
    
    # create list consisting of the vertex id -> create openmaya object to represent every vertices in the mesh
    verts_id = list(range(num_verts)) 
    vertex_fn = om.MFnSingleIndexedComponent() #integer, make it identify ID.
    shape_comp = vertex_fn.create(om.MFn.kMeshVertComponent) #create container for om to identify
    vertex_fn.addElements(verts_id) #add the elements into the container so that om knows what it is.
    
    weights, influence_count = obj_skin.getWeights(dag_path, shape_comp) # returns MDoubleArray vertex by vertex eg. vertex 0 consist of v0_j0, v0_j1, v0_j2 as one block of data for vertex
    
    influence_dags = obj_skin.influenceObjects() 
    
    # sanity checks.
    # influence count refers to number of data in the width of one block, eg v0_j0, v0_j1, v0_j2 has 3 piece of data in the block.
    # influence dag refers to the number of influences obj in the skincluster
    # comparing both makes sure that they are the same before moving forward, if they do not the mapping and the flat array layout are not compatible.
    if influence_count != len(influence_dags):
        cmds.warning(
            f"getWeights returned {influence_count} influences,"
            f"but the cluster has {len(influence_dags)}."
            "check and rectify"
        )
        return 
    #actual length of array vs expected. as in theory they should be the same, fallback to stop processing from continuing if not equal.
    expected = len(verts_id) * influence_count
    if len(weights) != expected:
        cmds.warning(f"Expected {expected} amount of weights, got {len(weights)} instead.")
        return 
    
    # check which influences slots exist for each vertex 
    weight_plug = obj_skin.findPlug("weights", False)
    weight_list_attr = obj_skin.findPlug("weightList", False).attribute()
    
    #convert ID to dense slot
    # joy of dictionary comprehension instead of looping
    logical_to_slot = {
        obj_skin.indexForInfluenceObject(dag): slot # ID : SLOT
        for slot, dag in enumerate(influence_dags) 
    }
    
    influence_names = [dag.partialPathName() for dag in influence_dags] # total list of joints that has influence on the skincluster 
    
    skin_weights = {}
    
    for vertex_id in range(num_verts):
        # point to weight plug at this vertex
        weight_plug.selectAncestorLogicalIndex(vertex_id, weight_list_attr) # change the weight list to vertex_id
        # get influence indices for this vertex
        existing_ids = weight_plug.getExistingArrayAttributeIndices()
    
        vertex_weights = {}
        base = vertex_id * influence_count
        # loop and read from the array
        for influence_id in existing_ids:
            slot = logical_to_slot.get(influence_id)
            if slot is None:
                continue
            vertex_weights[slot] = weights[base + slot] #vertex_weights[0] = weights[base + 0] etc 0: 0.8 in json
    
        skin_weights[vertex_id] = vertex_weights

    return{
            "id": dag_path.fullPathName(),
            "shape": dag_path.fullPathName(),
            "vertex_count": num_verts,
            "influences": influence_names,
            "weights": skin_weights,
        }    

############# Main Function #############

def export_skinweight():
    # identify folder in window
    result = cmds.fileDialog2(
        fm=0,
        caption = "Provide a path to save the exported skin weight",
        fileFilter="JSON(*.json)",
        )
    if not result:
        return
    
    # add json to file end path if it doesnt have one.
    export_path = result[0]
    if not export_path.lower().endswith(".json"):
        export_path += ".json"

    # get the skincluster of each mesh
    shapes = cmds.ls(selection=True, dag=True, type='mesh') or []
    shapes = [s for s in shapes if not cmds.getAttr(s + ".intermediateObject")] # remove excess shapes that does not consist of the skincluster

    if not shapes:
        cmds.warning("Select at least one mesh with skincluster")
        return

    meshes = []

    #loop the build payload function to store multiple mesh's information
    for shape in sorted(shapes):
        mesh_payload = build_multimesh_payload(shape)
        if mesh_payload:
           meshes.append(mesh_payload)
    if not meshes:
        cmds.warning("No skinned mesh was found") 
        return 

    payload = {
        "format": "maya_skin_weights",
        "tool_version": 3,
        "maya_version": cmds.about(version=True),
        "meshes": meshes,
    }
    try: 
        with open(export_path, 'w', encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
    except OSError as exc:
        cmds.warning(f"Could not write {export_path}: {exc}")
        return
    print(f"Exported {len(meshes)} mesh's skinning to {export_path}")
export_skinweight() 