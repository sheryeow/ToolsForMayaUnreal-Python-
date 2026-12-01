# Import Unreal Module
import unreal
import rules

################################# Build Plan #################################

def build_rename_plan(assets, **options):
    plan = []
    start = options.pop("start_index", 1)

    for offset, asset in enumerate(assets):
        original_name = asset.get_name()
        new_name = rules.process_asset_name(original_name, index=offset + start, **options)
        folder = asset.get_path_name().split(".")[0].rsplit("/", 1)[0] 
        print (folder) #testing

        if original_name == new_name:
            continue
        reason = rules.invalid_asset_name_reason(new_name)
        if reason:
            plan.append({"asset": asset, 
                         "ok": False, 
                         "reason": reason,
                         "old_path": None, 
                         "new_path": None})
            continue

        plan.append({
            "asset": asset,
            "ok": True,
            "old_name": original_name,
            "new_name": new_name,
            "old_path": f"{folder}/{original_name}",
            "new_path": f"{folder}/{new_name}",
        })

    return plan

################################# Execution #################################

def apply_plan(plan):
    results = []
    actionable = [item for item in plan if item["ok"]]

    with unreal.ScopedEditorTransaction("Rename Assets"):
        with unreal.ScopedlowTask(len(actionable), "Renaming Assets") as task:
            task.make_dialog(True)
            for item in actionable:
                if task.should_cancel():
                    results.append(False, "Cancelled by user")
                    break
                task.enter_progress_frame(1)

                if unreal.EditorAssetLibrary.does_asset_exist(item["new_path"]):
                    results.append(False, f"{item['old_path']} -> {item['new_path']}")

    return results

def rename_assets(assets, **options):
    return apply_plan(build_rename_plan(assets, **options))

def rename_selected(**options):
    return rename_assets(unreal.EditorUtilityLibrary.get_selected_assets(), **options)






