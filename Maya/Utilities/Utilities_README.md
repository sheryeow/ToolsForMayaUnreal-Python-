# Utilities — Maya tooling

Four Maya-side tools and one dockable panel: LOD generation, pre-export checks,
FBX export, and texel-density measurement. Built for a Maya → Unreal/Unity
asset pipeline.

Tested on Maya 2023 (Python 3.9, PySide2) and Maya 2025 (Python 3.11, PySide6).
Export is FBX only, through the `fbxmaya` plugin.

## Installation

Copy the files into the project so the folder looks like this:

```
D:\PythonOwnProject\
  Utilities\
    core.py
    MayaUtility.py
    LodGenerator.py
    texturedensitytool.py
    ui\
      utility_panel.py
```

No `__init__.py` is required (namespace packages). The custom Tools menu in
`_init_.py` picks up any module that exposes `main()`, so the panel appears
under a `Ui` submenu.

If you keep tools inside Maya's own scripts folder instead, the same layout
works under `Documents\maya\<version>\scripts\Utilities\`.

Start the panel manually:

```python
import sys
sys.path.insert(0, r"D:\PythonOwnProject")
import Utilities.ui.utility_panel as panel
panel.main()
```

The panel docks on the right. Calling `main()` again raises the existing dock.

## Usage

### Panel

Three tabs, all driven by the current Maya selection:

- **LOD** — pick a mesh, choose a preset, *Generate* creates `Name_LOD0..N`
  (LOD0 is the original). *Export files* writes one FBX per level.
- **Check** — choose Unreal or Unity, tick *Strict* if moved/rotated objects
  should fail. *Check selection* writes nothing; *Export FBX* runs the same
  checks and then exports.
- **Density** — texture size (`2048` or `2048x1024`), target band in px/cm,
  *Measure selection*.

### Scripting

```python
import sys
sys.path.insert(0, r"D:\PythonOwnProject")
from Utilities import LodGenerator, MayaUtility, texturedensitytool

lods = LodGenerator.lod_generator("hero", LodGenerator.pc_present)
MayaUtility.export_lod_files(lods, r"D:\export\hero")

MayaUtility.pre_export_validation(strict=False, engine="unity")   # True/False
MayaUtility.export_selected_fbx(r"D:\export\hero.fbx", objects=["heroShape"])

result = texturedensitytool.cal_density("heroShape", 2048)
# {"density": 20.48, "verdict": "ok", "area_cm2": 10000.0, ...}
```

`rotation_to_orient(jnts)` bakes joint rotation into `jointOrient`. It raises
`RuntimeError` if any joint already has a skinCluster — bake before binding.

## Limitations

- **Density is an average.** UV area over surface area, using the current UV
  set. Stretched or overlapping islands can average to "ok".
- **Thresholds are policy, not physics.** The 5–25 px/cm band is a default;
  mobile, PC and hero assets do not share a target.
- **Validation scope.** Scale ≠ 1 is an error; translate/rotate are warnings
  unless `strict=True`. N-gons are reported as errors even though both engines
  triangulate on import — treat that as a topology rule.
- **Namespace check is Unity-only** and only runs when `engine="unity"`. It is
  a warning unless `strict=True`. `:` is invalid in C# identifiers; Unreal was
  not tested with `:` names, so stripping for both is the safe default.
- **LOD0 is the original mesh**, not a copy. Re-running the generator does not
  replace the previous LODs: Maya renames the new duplicates (`hero_LOD4`, …),
  so the scene accumulates meshes and a later export can pick up the wrong set.
- **No LOD switch distances.** With `group=False` (the default) no `lodGroup`
  is created, so LODs do not switch in Maya's viewport. That is intentional for
  a separate-file pipeline; the engines switch on screen size.
- **Export is not atomic.** Validation runs once before any write, but a disk
  failure mid-batch leaves earlier files. `force=True` skips validation.
- **Engine rules are shared.** The `engine` argument currently affects only the
  namespace check. Units, axis conversion and LOD import are import settings in
  Unreal/Unity, not in this code.
- **Panel checks can drift.** The Check tab composes `check_ngon`,
  `check_transform` and `check_namespace` itself, while the export gate calls
  `pre_export_validation`. A rule added to one is not automatically in the other.
- **FBX only.** No USD, no glTF. The exporter needs the `fbxmaya` plugin.
