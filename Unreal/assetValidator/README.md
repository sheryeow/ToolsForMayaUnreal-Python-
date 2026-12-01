# Asset Validator — Unreal Editor Utility Widget

Rule-based asset validation for Unreal Editor projects. Scans the asset registry for naming
convention, texture size and shipping-safety problems, checks references across the whole
project, and renames individual assets on demand. Results appear in an Editor Utility Widget
and are written to `Saved/ValidationReport.json`.

**Engine: Unreal Engine 5.7 (Windows), tested against a 5.7 project.**
Requires **UE 5.1+** — the tool reads `AssetData.asset_class_path`, which does not exist on
4.27 / 5.0. It also uses `StaticMeshEditorSubsystem` for LOD queries and `ScopedEditorTransaction`
for renames. The widget and the row class are **not** included as assets (`.uasset` files are
binary and version-locked); this README contains the steps to create them.

---

## Contents

```
Content/Python/
  rules.py                    pure rules + DEFAULT_CONFIG + helpers (no unreal import)
  tool.py                     registry scan, checks, runner, log + JSON report
  references.py               unused assets, broken dependencies, dependency tree
  bp.py                       Blueprint library + row data mapping
  renaming.py                 bulk rename transforms (library, no UI)
  test_rules.py               unit tests for rules.py (runs without Unreal)
  example_init_unreal.py      the one line your project's init_unreal.py needs
  validation_config.sample.json
```

---

## Installation

1. **Enable the plugin.** Edit > Plugins > *Python Editor Script Plugin* → enable → restart.
2. **Copy the files.** Put everything from `Content/Python/` into `<Project>/Content/Python/`.
3. **Register the classes.** Add to `<Project>/Content/Python/init_unreal.py` (create it if it
   does not exist, append if it does):

   ```python
   import bp
   ```

   Without this, the Blueprint nodes do not exist at editor start.
4. **Create the row data class — `BP_ValidationRowData`** (Blueprint Class, parent `Object`),
   recommended location `/Game/Validation/`:

   | Variable | Type | Setting |
   |---|---|---|
   | `asset_name` | String | **Instance Editable** ✔ |
   | `asset_path` | String | **Instance Editable** ✔ |
   | `issue` | String | **Instance Editable** ✔ |
   | `severity` | String | **Instance Editable** ✔ |

   *Instance Editable is not optional* — Python's `set_editor_property` refuses to write
   variables that are not editable on instances. Compile and save.

5. **Create the config.** Copy `validation_config.sample.json` to
   `<Project>/Content/Python/validation_config.json` and set at least:

   ```json
   "row_data_class": "/Game/Validation/BP_ValidationRowData"
   ```

6. **Restart the editor** so the `uclass` registrations load.
7. Build the two widgets below.

---

## Widget: `WBP_ValidationRow` (one list row)

1. New Widget Blueprint, name `WBP_ValidationRow`.
2. Class Settings → Interfaces → add **User Object List Entry**.
3. Hierarchy:

   ```
   Size Box                 Height Override: 28
   └ Horizontal Box
      ├ Text Block  (name: NameText)      slot width 180, Overflow: Ellipsis
      ├ Text Block  (name: PathText)      slot width 260, Overflow: Ellipsis
      ├ Text Block  (name: SeverityText)  slot width 70
      └ Text Block  (name: IssueText)     slot Fill, Auto Wrap Text: on
   ```

4. Graph — the list entry event:

   ```
   On List Item Object Set (ListItemObject)
     → Cast To BP_ValidationRowData
       As BP Validation Row Data
         → Set Text (NameText)     ← Asset Name
         → Set Text (PathText)     ← Asset Path
         → Set Text (SeverityText) ← Severity
         → Set Text (IssueText)    ← Issue
   ```

   A `Print String` on `Cast Failed` is worth keeping while wiring; it prints the class of the
   object that actually arrived.

---

## Widget: `EUW_AssetValidator` (the tool window)

1. New Editor Utility Widget, name `EUW_AssetValidator`.
2. Hierarchy — the **Fill chain matters**, a `Wrap Box` or any `Auto` slot above the ListView
   stops it from scrolling:

   ```
   Vertical Box
   ├ Text Block  "Asset Validator"
   ├ Horizontal Box                 ← buttons
   │   ├ Button "Run Validator"
   │   ├ Button "Run References Check"
   │   ├ Button "Run Rename"
   │   ├ Check Box "Show info"
   │   └ Text Block "Show info"
   ├ Horizontal Box                 ← summary line
   │   ├ Text Block "Summary"
   │   └ Text Block (name: StatusText)
   ├ Text Block  "Status:"
   ├ Horizontal Box                 ← column headers, same widths as the row
   │   ├ Text Block "Asset"     width 180
   │   ├ Text Block "Path"      width 260
   │   ├ Text Block "Severity"  width 70
   │   └ Text Block "Issue"     Fill
   └ Size Box  Height Override 500
       └ List View (name: IssuesListView)
            Entry Widget Class = WBP_ValidationRow
            slot Fill inside the Size Box
   ```

   The Size Box is optional if every container from the root down has `Slot Size = Fill`;
   a fixed height is less fragile while building.

3. Variables:
   - `SelectedRow` — type `BP_ValidationRowData` (Object Reference).

4. **Run Validator** graph:

   ```
   On Clicked → Run Validation Bp (Root Path = "/Game", Include Info = CheckBox → Is Checked)
              → Clear List Items (IssuesListView)
              → Set List Items   (IssuesListView, In List Items = return value)
              → Set Text (StatusText) ← Last Message Bp
   ```

   Replace `Run Validation Bp` with `Run Reference Checks Bp` for the second button.

5. **Selection** graph:

   ```
   On Item Selection Changed (IssuesListView)
     → Cast To BP_ValidationRowData
       → Set SelectedRow
       → Set Text (RenameTextBox) ← Asset Name   (add a Text → String conversion if asked)
   ```

6. **Run Rename** graph:

   ```
   On Clicked → Is Valid (SelectedRow) → Branch
     True  → Rename Asset Bp
                Folder      ← SelectedRow → Get Asset Path
                Asset Name  ← SelectedRow → Get Asset Name
                New Name    ← RenameTextBox → Get Text
             → Set Text (StatusText) ← Last Message Bp
     False → Set Text (StatusText) "Select a row first."
   ```

   Do **not** build the path with `Format Text`. Passing folder and name separately is what
   keeps stray quotes out of the path.

7. Open it from the Content Browser: right-click `EUW_AssetValidator` → *Run Editor Utility Widget*.

---

## Using the tool

| Control | Effect |
|---|---|
| Run Validator | naming, texture suffix, power-of-two, size budget, LOD, sandbox references |
| Run References Check | unused assets + broken dependencies (two registry queries per asset — slow) |
| Show info | include `Info` findings; the status line always reports how many were hidden |
| Run Rename | renames the selected row's asset; rejects invalid characters and collisions |

Every action writes a status line, including failures — read it before changing any wiring.

---

## Checks

| Check | Applies to | Severity | Loads asset |
|---|---|---|---|
| Naming prefix | classes in `prefix_map` | Warning | no |
| Texture suffix | `Texture2D` | Warning | no |
| Power-of-two | `Texture2D` | Error | yes |
| Size budget by folder | `Texture2D` | Warning | yes |
| LOD count vs triangle count | `StaticMesh` | Warning | yes |
| Outside asset referencing sandbox content | all | Error | no |
| No hard referencers (unused) | all | Info | no |
| Missing dependency | all | Warning | no |

`deep=False` runs only the checks that need no asset load (names, sandbox references).

---

## Configuration

`validation_config.json` next to the scripts. Every key is optional; missing keys inherit from
`rules.DEFAULT_CONFIG`.

```json
{
  "prefix_map":               { "StaticMesh": "SM_", "Blueprint": "BP_", "Material": "M_" },
  "texture_suffixes":         ["_BC", "_N", "_ORM", "_E", "_M", "_R", "_AO"],
  "texture_max_size":         { "characters": 2048, "props": 1024, "background": 512 },
  "texture_default_max_size": 4096,
  "forbidden_path_segments":  ["Developers"],
  "tri_count_lod_threshold":  5000,
  "row_data_class":           "/Game/Validation/BP_ValidationRowData",
  "unused_ignore_classes":    ["World", "LandscapeStreamingProxy", "Level"]
}
```

- Unknown keys log `Config key 'x' is not recognised - ignoring.`
- Wrong types log `Config key 'x' has wrong type (...) - ignoring.` and keep the default.
- Malformed JSON logs `Config unreadable (...)` and the run continues on defaults.
- **`texture_max_size` keys must be lowercase** — folder names are lowercased before lookup.

---

## Blueprint API

| Function | Returns |
|---|---|
| `run_validation_bp(root_path, include_info)` | `Array<Object>` of `BP_ValidationRowData` |
| `run_reference_checks_bp(root_path, include_info)` | `Array<Object>` of `BP_ValidationRowData` |
| `last_message_bp()` | `String` — status of the most recent call |
| `rename_asset_bp(folder, asset_name, new_name)` | `Bool` |

Python callers can skip the Blueprint layer entirely:

```python
import tool
report = tool.run("/Game")            # logs + writes JSON, returns a dict
report = tool.run("/Game", deep=False)
```

---

## Output

Log:

```
Validation complete [deep]: 342/342 assets checked, 0 check failure(s).
Findings: 3 error(s), 15 warning(s), 0 info - 18 total.
```

States: `complete`, `CANCELLED [...] after X/Y`, `found no assets [...]`.
`CHECK FAILED: <ExceptionType>` findings are tool faults, not content faults.

`Saved/ValidationReport.json` is overwritten each run: `generated`, `root_path`, `mode`,
`processed`, `total`, `cancelled`, `failed`, `counts`, `findings` (sorted by severity, path, asset).

---

## Tests

```bash
python test_rules.py
```

Runs without Unreal. Covers power-of-two, path segments, texture budget, finding shape and
severity guard, severity counts, package splitting, name transforms. Exit code 1 on failure, so
it works as a CI step.

---

## Development rules

1. **Restart the editor after editing `rules.py`, `tool.py`, `references.py`, `bp.py` or
   `renaming.py`.** The editor caches modules; reloading does not re-register `uclass` types.
2. **Changing a `ufunction` signature requires a restart and re-adding the node** in the widget
   graph. Existing nodes keep the old pin types.
3. **Pure logic belongs in `rules.py`** with a test in `test_rules.py`. Anything touching
   `unreal` belongs in `tool.py`, `references.py` or `bp.py`.
4. **Never concatenate asset paths in Blueprint.** Two bugs in development came from `Format
   Text` / `To Text` inserting quote characters into paths; build paths in Python.

---

## Limitations

- **Single-asset rename only.** `renaming.py` supports bulk transforms but has no UI. Renaming a
  referenced asset leaves a redirector — run *Fix Up Redirectors* afterwards.
- **The list does not refresh after a rename**; re-run the validator.
- **All calls block the editor** behind a modal slow task.
- **Deep scans load assets.** Texture checks load every `Texture2D`; an 8K texture can request
  gigabytes of derived-data memory. Prefer folder roots or `deep=False` on large projects.
- **Reference checks are linear.** Two registry queries per asset.
- **Budget rules are folder-name heuristics.** Unlisted folders and root assets fall back to
  `texture_default_max_size`.
- **Info findings are hidden by default**; the status line reports the hidden count.
- **No headless/CI mode yet.** The intended design: run
  `UnrealEditor-Cmd.exe <Project>.uproject -run=pythonscript -script="<Project>/Content/Python/<headless>.py" -unattended -nosplash -nullrhi`,
  with a script that imports `tool` (not `bp`) and calls `tool.run("/Game")`. Before that works:
  a `show_dialog=False` path for `ScopedSlowTask`, an exit-code policy (the commandlet exits 0
  even with findings), and a verified `sys.path` for `Content/Python` in the commandlet context.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Cast to BP_ValidationRowData` becomes a bad node after restart | class asset missing/moved when the widget saved | compile the BP class, delete and re-add the cast |
| `Property 'asset_name' ... cannot be edited on instances` | variable not instance-editable | tick **Instance Editable** on all four variables |
| `AttributeError: module 'rules' has no attribute ...` | stale module | restart the editor |
| `row data class not found: ''` in the status line | `row_data_class` not configured | set it in `validation_config.json` |
| run reports `0 assets` | root path empty or wrong | check the node's `Root Path` pin (empty falls back to `/Game` with a warning) |
| list does not scroll | `Wrap Box` or an `Auto` slot above the ListView | make every slot in the chain `Fill`, or wrap the ListView in a Size Box |
| rows show no text | cast failing, or `Set Text` targets the wrong widget | check the cast-failed print, then each `Target` pin |
| rename reports `contains invalid characters` with a quote | path concatenated in Blueprint | pass `folder` and `asset_name` separately |
| rename reports `Could not find the source asset` | source path wrong (quote, stale row) | re-run the validator, select the row again |
| `get_referencers` returns `None` | package missing or no dependency data | verify with `does_asset_exist`; save the asset |
