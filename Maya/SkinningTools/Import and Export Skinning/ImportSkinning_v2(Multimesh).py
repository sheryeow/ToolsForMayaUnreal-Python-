#this is a code to import skin weight most accurately

# Import Maya Module
import maya.cmds as cmds
import maya.api.OpenMaya as om
import maya.api.OpenMayaAnim as omAnim

# Import Standard Module
import json

SUPPORTED_VERSION = {3}

############# Helper Function #############

def getskin_api(mesh_dag):
    it_graph = om.MItDependencyGraph(
        mesh_dag.node(), 
        om.MFn.kSkinClusterFilter, #cheaper then kPlugLevel
        om.MItDependencyGraph.kUpstream,
        )
    while not it_graph.isDone():
        current_node = it_graph.currentNode()
        if current_node.hasFn(om.MFn.kSkinClusterFilter):
            return current_node
        it_graph.next()
    return None

def load_skin_path(path):
    #Check on the file to make sure that the tool version is correct and the file selected match what was needed
    with open(path, 'r', encoding="utf-8") as f:
        data = json.load(f)

    if data.get("format") != "maya_skin_weights":
        raise RuntimeError("Not a Maya skin weight tool file.")

    version = data.get("tool_version")
    if version not in SUPPORTED_VERSION:
        raise RuntimeError(
            f"Unsupported skin weight tool version: {version}. "
            f"Supported: {sorted(SUPPORTED_VERSION)}"
        ) 

    return data

def apply_mesh_skin(mesh_dag, mesh_data):
    skin_node = getskin_api(mesh_dag)
    if not skin_node:
        cmds.warning(f"No skincluster has been found in {mesh_dag}")
        return False
            
    skin_fn = omAnim.MFnSkinCluster(skin_node)
    
    # get number of influences in order to validate the vertex count
    target_verts = om.MFnMesh(mesh_dag).numVertices
    file_verts = mesh_data["vertex_count"]
    
    if target_verts != file_verts:
        cmds.warning(
            f"Target mesh vertex count mismatch. file={file_verts}, target={target_verts}"
        )
        return False
    
     # build influence table to link logic index, file slot and target column/slot. 
    
    target_dags = skin_fn.influenceObjects() #search for skincluster's influenced joints
    target_indices = om.MIntArray() #build array group
    target_slot_by_name = {} #build group to map joint name to target slot
    
    for target_slot, dag in enumerate(target_dags):
        target_indices.append(
                skin_fn.indexForInfluenceObject(dag)
            )
        target_slot_by_name[dag.fullPathName()] = target_slot
        target_slot_by_name.setdefault( #full path safer
            dag.partialPathName(), target_slot
        )
    file_slot_to_target_slot = {}
    missing = [] #fallback for any missing file to target 
    
    
    for file_slot, name in enumerate(mesh_data["influences"]): #grab joint name and slot from file
        target_slot = target_slot_by_name.get(name) #set target slot based on joint name
    
        if target_slot is None:
                    missing.append(name) 
        else:
            file_slot_to_target_slot[file_slot] = target_slot 
    if missing:
        cmds.warning(
            f"{len(missing)} influence(s) are missing on target: {missing[:5]}"
        )
    else:
        print("Influences matches; normalization only affected float precision.")
    
    
    if not file_slot_to_target_slot:
        cmds.warning("No file influences matched the target skinCluster")
        return False
    
    #build arry to apply setWeights function (wants one value for every vertex x every target influence)
    inf_count = len(target_dags) # number of target influences
    weight_array = om.MDoubleArray(target_verts*inf_count, 0.0) #set all to 0.0 to be replaced by the one in the file
    
    for vtx_str, vtx_data in mesh_data["weights"].items():
        vtx_id = int(vtx_str)
    
        if not (0 <= vtx_id < target_verts):
            continue
    
        base = vtx_id * inf_count
    
        for file_slot_str, value in vtx_data.items():
            #file slot -> target slot
            file_slot = int(file_slot_str)
            target_slot = file_slot_to_target_slot.get(file_slot)
    
            if target_slot is None:
                continue
                    
            weight_array[base + target_slot] = float(value)
    
    # setWeight with undo in mind
    # all vertices in this mesh
    vtx_fn = om.MFnSingleIndexedComponent() 
    all_vtx_obj = vtx_fn.create(om.MFn.kMeshVertComponent)
    vtx_fn.addElements(list(range(target_verts)))
    try:
        skin_fn.setWeights(
            mesh_dag,
            all_vtx_obj,
            target_indices,
            weight_array,
            True,
            )
        print("Imported Successfully")
    except RuntimeError as exc:
        cmds.warning(f"Failed to set skin weights on {mesh_dag}: {exc}")
        return False
    
    return True

############# Main Function #############
def import_skinning():
    #select file -> check file -> establish Mfn data -> search for skincluster in the mesh -> if yes replace it -> if no, create and put it on.
    shapes = cmds.ls(
        selection=True,
        dag=True,
        type='mesh',
        long=True,
    ) or []

    shapes = [
        shape for shape in shapes
        if not cmds.getAttr(shape + ".intermediateObject")
    ]

    if not shapes:
        cmds.warning("Select at least one mesh.")
        return
    
    else:
     # load file
        path_result = cmds.fileDialog2(fileFilter="JSON(*.json)",
                                    dialogStyle=2,
                                    fm=1,
                                    caption="Import Skin Weight")
                                    
        if not path_result:
            cmds.warning("Invalid path, import cancelled")
            return

        import_path = path_result[0]
        data = load_skin_path(import_path)
        mesh_by_path = {
            mesh["shape"]: mesh
            for mesh in data["meshes"]
        }
    
        mesh_by_id = {
            mesh["id"]: mesh
            for mesh in data["meshes"]
        }
        cmds.undoInfo(openChunk=True, chunkName="Import Skin Weights")

        imported = 0
        failed = 0

        try:

            for shape in sorted(shapes):
                selection_list = om.MSelectionList()
                selection_list.add(shape)
                mesh_dag = selection_list.getDagPath(0)

                shape_path = mesh_dag.fullPathName()
                mesh_data = (mesh_by_path.get(shape_path) or mesh_by_id.get(shape_path))

                if not mesh_data:
                    cmds.warning(f"No skin weight record found for {shape_path}")
                    continue
        
                if apply_mesh_skin(mesh_dag, mesh_data):
                    imported += 1
                else:
                    failed += 1
        finally:
            cmds.warning(f"Imported: {imported}, failed: {failed}")
            cmds.undoInfo(closeChunk=True)
        

import_skinning()