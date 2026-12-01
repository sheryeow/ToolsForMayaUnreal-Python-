# Import Unreal Module
import unreal
import rules
import tool


def reference_options(include_soft=False):
    options = unreal.AssetRegistryDependencyOptions()
    options.set_editor_property("include_hard_package_references", True)
    options.set_editor_property("include_soft_package_references", include_soft)
    options.set_editor_property("include_searchable_names", False)
    options.set_editor_property("include_soft_management_references", False)
    options.set_editor_property("include_hard_management_references", False)
    return options


def referencers(registry, package, include_soft=False):
    found = registry.get_referencers(package, reference_options(include_soft))
    return [str(r) for r in (found or []) if str(r) != str(package)]


def find_unused_assets(registry, all_assets, task=None):
    findings = []
    ignore = tool.CONFIG.get("unused_ignore_classes", [])
    for asset in all_assets:
        if task is not None:
            if task.should_cancel():
                break
            task.enter_progress_frame()
        if str(asset.asset_class_path.asset_name) in ignore:
                continue
        package = str(asset.package_name)
        if referencers(registry, package):
            continue
        soft = referencers(registry, package, include_soft=True)
        findings.append(rules.finding(
            str(asset.asset_name),
            rules.split_package(package)[0],
            "No hard referencers. " + ("Soft references only." if soft else "No references at all."),
            rules.SEV_INFO,
        ))
    
    return findings


def find_broken_references(registry, all_assets, root_path="/Game", task=None):
    findings = []
    for asset in all_assets:
        if task is not None:
            if task.should_cancel():
                break
            task.enter_progress_frame()
        package = str(asset.package_name)
        for dep in registry.get_dependencies(package, reference_options(True)) or []:
            dep = str(dep)
            if not dep.startswith(root_path):
                continue
            if not registry.get_assets_by_package_name(dep):
                findings.append(rules.finding(
                    str(asset.asset_name),
                    rules.split_package(package)[0],
                    f"Missing dependency '{dep}'.",
                    rules.SEV_WARNING,
                ))
    return findings


def dependency_tree(registry, package, max_depth=10, root_path="/Game"):
    visited = set()
    queue = [(str(package), 0)]
    tree = {}
    while queue:
        current, depth = queue.pop(0)
        if current in visited or depth > max_depth:
            continue
        visited.add(current)
        deps = [str(d) for d in registry.get_dependencies(current, reference_options(True)) or []]
        project_deps = [d for d in deps if d.startswith(root_path)]
        tree[current] = project_deps
        for dep in project_deps:
            if dep not in visited:
                queue.append((dep, depth + 1))
    return tree


def run_reference_checks(root_path="/Game"):
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    all_assets = registry.get_assets_by_path(root_path, recursive=True) or []

    findings = []
    with unreal.ScopedSlowTask(len(all_assets) * 2, "Checking references") as task:
        task.make_dialog(True)
        findings.extend(find_unused_assets(registry, all_assets, task))
        findings.extend(find_broken_references(registry, all_assets, root_path, task))
    
    return findings

