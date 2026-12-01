import re

DEFAULT_CONFIG = {
    "prefix_map": {
        "StaticMesh": "SM_", "SkeletalMesh": "SK_", "Skeleton": "SKEL_",
        "Material": "M_", "MaterialInstanceConstant": "MI_", "MaterialFunction": "MF_",
        "Blueprint": "BP_", "WidgetBlueprint": "WBP_",
        "AnimSequence": "A_", "AnimBlueprint": "ABP_", "AnimMontage": "AM_",
        "BlendSpace": "BS_", "NiagaraSystem": "NS_", "NiagaraEmitter": "NE_",
        "SoundWave": "SW_", "SoundCue": "S_",
    },
    "texture_suffixes": ["_BC", "_N", "_ORM", "_E", "_M", "_R", "_AO"],
    "texture_max_size": {"characters": 2048, "props": 1024, "background": 512},
    "texture_default_max_size": 4096,
    "forbidden_path_segments": ["Developers"],
    "tri_count_lod_threshold": 5000,
    "row_data_class": "",
    "unused_ignore_classes": ["World", "LandscapeStreamingProxy", "Level"],
}

SEV_ERROR = "Error"
SEV_WARNING = "Warning"
SEV_INFO = "Info"
VALID_SEVERITIES = (SEV_ERROR, SEV_WARNING, SEV_INFO)

################################# Helpers #################################

def split_package(package):
    folder, _, name = str(package).rpartition("/")
    return folder, name

def is_power_of_two(n):
    return n > 0 and (n & (n - 1)) == 0

def path_segments(path):
    """Lowercased folder names in a package path. Empty strings dropped."""
    return [segment.lower() for segment in str(path).split("/") if segment]

def path_has_segment(path, segment):
    """True only when a whole folder name matches. '/Game/Backgrounds' != 'background'."""
    return segment.lower() in path_segments(path)

def path_matches_any_segment(path, segments):
    """Return the first matching segment from segments, or None."""
    present = path_segments(path)
    for candidate in segments:
        if candidate.lower() in present:
            return candidate
    return None

def get_texture_budget(path, max_size_table):
    """Leftmost matching folder wins. Returns (segment, budget) or (None, None)."""
    for segment in path_segments(path):
        budget = max_size_table.get(segment)
        if budget is not None:
            return segment, budget
    return None, None

def finding(asset, path, issue, severity=SEV_ERROR, fixable=False):
    #put assets and finding into dictionary and put in the severity 
    if severity not in VALID_SEVERITIES:
        raise ValueError(f"unknown severity: {severity!r}")
    return{
        "asset": asset,
        "path" : path,
        "issue": issue,
        "severity": severity,
        "fixable": fixable
    }

def count_by_severity(results):
    counts = {SEV_ERROR: 0, SEV_WARNING: 0, SEV_INFO: 0}
    for result in results:
        counts[result["severity"]] = counts.get(result["severity"], 0) + 1
    return counts

################################# Name Processing #################################

def process_asset_name(current_name, prefix="", suffix="", find_str="", replace_str="",
                       remove_space=False, casing="none", clean_invalid_chars=True,
                       index=None, padding=2):
    name = current_name
    if find_str:
        name = name.replace(find_str, replace_str)
    name = f"{prefix}{name}{suffix}"
    if remove_space:
        name = name.replace(" ", "")
    if casing == "upper":
        name = name.upper()
    elif casing == "lower":
        name = name.lower()
    elif casing == "title":
        name = name.title()
    if clean_invalid_chars:
        name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    if index is not None:
        name = f"{name}_{index:0{padding}d}"
    return name

def invalid_asset_name_reason(name):
    if not name:
        return "empty name"
    if name != name.strip():
        return "leading or trailing whitespace"
    return None