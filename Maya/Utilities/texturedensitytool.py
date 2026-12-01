#texture budgeting tool for maya

#import Maya Module
import maya.cmds as cmds

#import normal module
import math

#get surface area of mesh
def get_surface_area(mesh):
    surface_area = cmds.polyEvaluate(mesh, area=True)
    return surface_area

#uv area
def get_uv_area(mesh):
    uv_area = cmds.polyEvaluate(mesh, uvArea=True)
    return uv_area

#compare texture target to mesh (eg create ui that ask for 1k, 2k or 4k or 254 254)
def cal_density(mesh, txt_res, txt_res_y=None, min_px=5.0, max_px=25.0):    
    #define width and height
    width = txt_res
    height = txt_res if txt_res_y is None else txt_res_y

    #compulate
    result = {
        "mesh" : mesh,
        "width" : width,
        "height" : height,
        "unit" : cmds.currentUnit(query=True, linear=True),
        "area_cm2" : None,
        "uv_area" : None,
        "density" : None,
        "verdict" : None,
    }

    area = get_surface_area(mesh)
    uv_area = get_uv_area(mesh)
    result["uv_area"] = uv_area
    result["area_cm2"] = area

    if area is None or area <= 0:
        result["verdict"] = "zero area"
        return result
    if uv_area is None or uv_area <= 0:
        result["verdict"] = "no UVs"
        return result

    #calculate density sqrt of area(txt) * sqrt of uv/ sqrt of area(of mesh)
    density = math.sqrt(width * height) * math.sqrt(uv_area) / math.sqrt(area)
    result["density"] = density

    if density > max_px:
        result["verdict"] = "too high"
    elif density < min_px:
        result["verdict"] = "too low"
    else:
        result["verdict"] = "ok"
    return result

def print_result(mesh, txt_res, txt_res_y=None, min_px=5.0, max_px=25.0):
    # print result for shelf / script editor
    result = cal_density(mesh, txt_res, txt_res_y, min_px, max_px)
    if result["density"] is None:
        print(f"Texel Density for {mesh}: {result['verdict']}")
        return result
    print(f'Texel Density for {mesh}: {result["density"]:.2f} px/cm '
          f'({result["width"]}x{result["height"]}, area {result["area_cm2"]:.2f} cm2)')
    print(result["verdict"])
    return result