#Import Unreal 
import unreal

# Import Standard Module
import json
import datetime

#Import System and Operation
import os 
import sys

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

import rules
import references

DEFAULT_LOCATION = "/Game"

################################# UNREAL HELPERS #################################

def get_asset_class_name(asset_data):
    return asset_data.asset_class_path.asset_name

def get_asset_name(asset_data):
    return str(asset_data.asset_name)

def get_package_path(asset_data):
    return str(asset_data.package_path)

def get_obj_path(asset_data):
    path = get_package_path(asset_data)
    name = get_asset_name(asset_data)
    return f"{path}/{name}.{name}"

def find_sandbox_asset(all_assets):
    return [a for a in all_assets if rules.path_matches_any_segment(get_package_path(a), CONFIG["forbidden_path_segments"])]

def load_config(path=None):
    config = dict(rules.DEFAULT_CONFIG)
    if path is None:
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "validation_config.json")

    if not os.path.isfile(path):
        unreal.log_warning(f"No config at {path} - using built-in defaults.")
        return dict(config)

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        unreal.log_error(f"Config unreadable ({exc}) - using built-in defaults.")
        return dict(config)

    for key, value in data.items():
        if key not in config:
            unreal.log_error(f"Config key '{key}' is not recognised - ignoring.")
            continue
        if type(value) is not type(config[key]):
            unreal.log_error(f"Config key '{key}' has wrong type ({type(value).__name__}) - ignoring.")
            continue
        config[key] = value

    return dict(config)


CONFIG = load_config()

################################# CHECKER FUNCTIONS #################################

def check_prefix(asset_data, results):
    class_name = str(get_asset_class_name(asset_data))
    expected_prefix = CONFIG["prefix_map"].get(class_name)
    if not expected_prefix:
        return #class is beyond what was written in
    name = get_asset_name(asset_data)
    if not name.startswith(expected_prefix):
        results.append(rules.finding(name, get_package_path(asset_data), f"Expected '{expected_prefix}' for {class_name}", rules.SEV_WARNING))

def check_texture_rules(asset_data, results, load_texture=True):
    class_name = str(get_asset_class_name(asset_data))
    if class_name != "Texture2D":
        return #not a texture

    name = get_asset_name(asset_data)
    path = get_package_path(asset_data)

    # suffix check
    suffixes = CONFIG["texture_suffixes"]
    if not any(name.endswith(suffix) for suffix in suffixes):
        results.append(rules.finding(name, path, f"Texture missing valid suffix {suffixes}.", rules.SEV_WARNING))

    if not load_texture:
        return

    # test if asset is loadable
    texture = unreal.EditorAssetLibrary.load_asset(get_obj_path(asset_data))

    if not isinstance(texture, unreal.Texture2D):
        results.append(rules.finding(name, path, "Could not load asset as Texture2D; size not checked.", rules.SEV_ERROR))
        return

    width = texture.blueprint_get_size_x()
    height = texture.blueprint_get_size_y()
    # load asset to check the dimensions
    if not rules.is_power_of_two(width) or not rules.is_power_of_two(height):
        results.append(rules.finding(name, path, f"Texture size {width}x{height} is not power-of-2.", rules.SEV_ERROR))

    # budget check
    category, max_size = rules.get_texture_budget(path, CONFIG["texture_max_size"])

    if max_size is None:
        category, max_size = "default", CONFIG["texture_default_max_size"]

    if width > max_size or height > max_size:
        results.append(rules.finding(name, path, f"Texture exceeds {category} budget of {max_size}px (is {width}x{height}).", rules.SEV_WARNING, fixable=False))

def check_static_mesh_lods(asset_data, results):
    class_name = str(get_asset_class_name(asset_data))
    if class_name != "StaticMesh":
        return

    name = get_asset_name(asset_data)
    path = get_package_path(asset_data)

    mesh = unreal.EditorAssetLibrary.load_asset(get_obj_path(asset_data))
    if not isinstance(mesh, unreal.StaticMesh):
        results.append(rules.finding(name, path, "Could not load mesh asset.", rules.SEV_ERROR, fixable=False))
        return

    sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    num_lods = sms.get_lod_count(mesh)
    num_tris = mesh.get_num_triangles(0)

    if num_tris > CONFIG["tri_count_lod_threshold"] and num_lods < 2:
        results.append(rules.finding(name, path, f"{num_tris} tris but only {num_lods} LOD(s). Needs LODs above {CONFIG['tri_count_lod_threshold']} tris.", rules.SEV_WARNING))

def check_sandbox_references(registry, all_assets, results):
    #something living outside the developer folder is referencing something IN the developer folder. These will be flagged    
    referencers_of = getattr(registry, "get_referencers", None)
    if referencers_of is None:
        results.append(rules.finding("(registry)", "", "Referencer API unavailable; sandbox reference check skipped.", rules.SEV_INFO, fixable=False))
        return
    options = references.reference_options(True)
    for asset in find_sandbox_asset(all_assets):
        sandbox_package = str(asset.package_name)
        for referencer in referencers_of(sandbox_package, options) or []:
            name = str(referencer)
            if name == sandbox_package:
                continue                                   # self-reference
            segments = [s.lower() for s in name.split("/")]
            if any(f.lower() in segments for f in CONFIG["forbidden_path_segments"]):
                continue                       # sandbox -> sandbox, allowed
            folder, referencer_name = rules.split_package(name)
            results.append(rules.finding(referencer_name, folder, f"References sandbox content '{sandbox_package}' - must not ship.", rules.SEV_ERROR,))
        

################################# RUN VALIDATION #################################

def run_validation(root_path="/Game", deep=True):
    asset_registry = unreal.AssetRegistryHelpers.get_asset_registry()
    all_assets = asset_registry.get_assets_by_path(root_path, recursive = True)

    results = []
    total = len(all_assets)
    processed = 0
    cancelled = False
    failed = 0

    with unreal.ScopedSlowTask(total, "Validating assets.....") as task:
        task.make_dialog(True)
        for asset_data in all_assets:
            if task.should_cancel():
                cancelled = True
                break
            task.enter_progress_frame(1)

            try:
                check_prefix(asset_data, results)
                check_texture_rules(asset_data, results, load_texture=deep)
                if deep:
                    check_static_mesh_lods(asset_data, results)

            except Exception as exc:
                failed += 1
                results.append(rules.finding(get_asset_name(asset_data), get_package_path(asset_data), f"CHECK FAILED: {type(exc).__name__}: {exc}", rules.SEV_ERROR, fixable=False))
            processed += 1

    try:
        check_sandbox_references(asset_registry, all_assets, results)
    except Exception as exc:
        failed += 1
        results.append(rules.finding("(registry)", "", f"CHECK FAILED: {type(exc).__name__}: {exc}", rules.SEV_ERROR, fixable=False))

    return {
        "results": results,
        "processed": processed,
        "total": total,
        "cancelled": cancelled,
        "failed": failed,
        "root_path": root_path,
        "mode": "deep" if deep else "registry-only",
    }


################################# REPORT WRITING #################################

def print_report(report):
    results = report["results"]
    counts = rules.count_by_severity(results)
    errors, warnings, infos = counts[rules.SEV_ERROR], counts[rules.SEV_WARNING], counts[rules.SEV_INFO]

    if report["cancelled"]:
        unreal.log_warning(f"Validation CANCELLED [{report['mode']}] after {report['processed']}/{report['total']} assets - partial results.")
    elif report["total"] == 0:
        unreal.log_warning(f"Validation found no assets [{report['mode']}] under the given root - nothing was checked.")
    else:
        unreal.log(f"Validation complete [{report['mode']}]: {report['processed']}/{report['total']} assets checked, {report['failed']} check failure(s).")

    unreal.log(f"Findings: {errors} error(s), {warnings} warning(s), {infos} info - {len(results)} total.")

    if not results:
        return

    for r in results:
        unreal.log(f"[{r['severity']}] {r['path']}/{r['asset']} — {r['issue']}")

def write_report(report):
    results = report["results"]
    counts = rules.count_by_severity(results)
    errors, warnings, infos = counts[rules.SEV_ERROR], counts[rules.SEV_WARNING], counts[rules.SEV_INFO]

    payload = {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "root_path": report["root_path"],
        "mode": report["mode"],
        "processed": report['processed'],
        "total": report['total'],
        "cancelled": report['cancelled'],
        "failed": report['failed'],
        "counts": {"error": errors, "warning": warnings, "info": infos, "total": len(results)},
        "findings": sorted(results, key=lambda r: (r["severity"], r["path"], r["asset"])),
    }

    out_path = unreal.Paths.project_saved_dir() + "ValidationReport.json"
    try:
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
        unreal.log(f"Report written: {out_path}")
    except OSError as exc:
        unreal.log_warning(f"Could not write report to {out_path}: {exc}")

################################# Changes Application Functions #################################
#### not use for now. 
def apply_renames(plan):
    log = []
    with unreal.ScopedSlowTask(len(plan), "Applying renames") as task:
        task.make_dialog(True)
        for item in plan:
            if task.should_cancel():
                log.append((False, "Cancelled by user"))
                break
            task.enter_progress_frame(1)

            old_path, new_path = item["old_path"], item["new_path"]
            if unreal.EditorAssetLibrary.does_asset_exist(new_path):
                log.append((False, f"Skipped '{old_path}': target '{new_path}' exists"))
                continue

            renamed = unreal.EditorAssetLibrary.rename_asset(old_path, new_path)
            if renamed:
                log.append((True, f"Renamed '{old_path}' -> '{new_path}'"))
            else:
                log.append((False, f"Failed to rename '{old_path}' -> '{new_path}'"))
    return log
###
################################# ENTRY POINT (for console testing) #################################

def run(root_path=DEFAULT_LOCATION, deep=True):
    """Validate, report to the log and to Saved/ValidationReport.json, return the report."""
    report = run_validation(root_path, deep)
    print_report(report)
    write_report(report)
    return report

if __name__ == "__main__":
    run()