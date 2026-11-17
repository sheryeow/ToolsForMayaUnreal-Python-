# Animation Retargeter

A small Maya tool that transfers motion from a source rig (typically mocap) onto a
target rig, using a saved table of `source control -> target control` pairs.

It does not copy curves between skeletons. It creates constraints, lets you check the
result, then bakes the constrained result onto the target and removes the constraints.

---

## Requirements

- Maya 2025 (PySide6).
- Three files in a folder named `RetargetTool` inside your Maya scripts folder:

```
Documents/maya/2025/scripts/RetargetTool/
    __init__.py
    Retargeting_UI.py
    Retargeting_lib.py
    templates/            optional, for shipped mappings
```

---

## Opening it

```python
import RetargetTool
RetargetTool.show_window()
```

After editing any of the files, reload — the previous window closes on its own:

```python
import importlib, RetargetTool
importlib.reload(RetargetTool)
RetargetTool.show_window()
```

---

## The window

| Control | What it does |
|---|---|
| **Set Directory** | Folder the template dropdown reads from. |
| **Template dropdown** | Loads a mapping into the table. Loading replaces the table. |
| **Source / Target** | The mapping. During Execute, `Source` is constrained to drive `Target`. |
| **Source / Target Namespace** | Optional prefix applied to every name at Execute time (`mixamorig:`). **Pick** fills the field from the selected node. |
| **Auto Fill selection from Maya** | When ticked, selecting a controller writes its name into the current cell. |
| **Add Row / Clear Table** | Edits the table by hand. |
| **Save Column as Template** | Writes the table to a `.json` file. |
| **Maintain Offset** | Keeps the target where it is when the constraint is created (default on). |
| **Execute Constraints** | Creates the constraints. Reports how many were made and which rows were skipped. |
| **Bake Animation** | Bakes the constrained result onto the targets, then removes the constraints. |
| **Remove Constraints** | Drops the constraints this session created. Tick *Delete Source Assets?* to also delete the source objects. |

---

## Workflow

1. **Load a template** (or fill the table by hand / with Auto Fill).
2. **Set the namespaces** if the rigs are namespaced. This is the most common reason
   for "0 constraints created".
3. **Execute Constraints.** Check the count in the dialog. Rows that could not resolve
   are listed with the missing node name.
4. **Scrub the timeline.** This is the preview — the target is being driven live.
5. **Bake Animation.** The motion is sampled onto keys, and the constraints are removed
   in the same undo step, so the curves become what drives the rig.
6. **Save the mapping** if you want to reuse it.

Order matters. Baking before Execute samples nothing. Removing constraints before Bake
gives you a rig with no motion and nothing stored.

Every action is one undo step: Execute, Bake and Cleanup each undo in a single `Ctrl+Z`.

---

## Templates

A template is a JSON object of `source: target`, using short names with no namespace:

```json
{
    "Hips": "RootX_M",
    "LeftShoulder": "FKShoulder_L",
    "LeftArm": "FKArm_L"
}
```

- Namespaces are deliberately **not** stored. The same template works on `CharA:` and
  `CharB:`; the namespace fields supply the context at run time.
- Because it is a JSON object, one source can only map to one target.
- Files are read and written as UTF-8.

---

## Which constraint gets created

The first word of the target's name decides:

| Target name starts with | Constraint | Effect |
|---|---|---|
| `root`, `rootx`, `hips`, `pelvis` | `parentConstraint` | translation + rotation |
| anything else | `orientConstraint` | rotation only |

This is a naming convention, not rig detection. If your root control is called
something else, either rename it or edit `ROOT_WORDS` in `Retargeting_lib.py`.

---

## When something looks wrong

| Symptom | Cause |
|---|---|
| `0 constraint(s) created.` | Names do not resolve. Check both namespace fields, then the spelling. |
| Rows listed as `not in scene` | The message names the exact node that failed. |
| `Bake failed: Nothing to bake` | No target in the table exists in the scene. |
| `Could not load template` | The JSON is malformed; the dialog gives the line and column. |
| Rig moves, but not the way the pose looks | Execute was run twice — two constraints on one control blend 50/50. Undo, then run once. |
| Rig stopped moving after Bake | Expected: the constraints were removed. The motion is now on curves. |

---

## Limits worth knowing

- The tool constrains whatever the target is. If that control already carries a
  constraint from the rig (an FK/IK blend, a space switch), the two will blend.
- Constraint direction is fixed: source drives target.
- The bake covers the playback range, not the keyed range.
- One source maps to one target per template.

This README was created through AI generation.