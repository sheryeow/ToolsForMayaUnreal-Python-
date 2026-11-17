# Developing this tool

Notes for whoever touches the code next
---

## Layering

```
__init__.py         window lifetime only: find, close, create, show
Retargeting_UI.py   widgets, undo chunks, selection watching, dialogs
Retargeting_lib.py  scene operations and file IO; no widgets, no dialogs
```

Rules that keep the layers honest:

- **`Retargeting_lib` never imports PySide6 and never shows a dialog.** It returns data
  or raises `ValueError`. The caller decides whether that becomes a message.
- **`Retargeting_lib` never prints.** A Maya GUI session has no visible stdout; anything
  the user must see travels back as a return value.
- **Only the UI opens undo chunks.** The lib does not know it is inside a transaction,
  which is what makes it reusable and nestable.

---

## One funnel

Every consumer that needs names from the table goes through `collect_pairs()`:

| Consumer | Reader | Namespaced |
|---|---|---|
| Execute | `collect_pairs()` | yes |
| Bake | `collect_pairs()` | yes |
| Cleanup | `collect_pairs()` | yes |
| Save | `collect_pairs()` + `_short_name()` | stripped on purpose |

The version of this file that had four separate loops over the table is why cleanup
deleted the wrong objects and saved templates did not reload. If a new feature needs the
table, add it to `collect_pairs()` or derive from its output. Do not call
`self.table.item(...)` anywhere else.

`_short_name()` exists so the *file* holds logical names while the *scene* receives
qualified ones. Save strips; Execute prefixes; `run_qualifier` refuses to double-prefix.

---

## Invariants

1. **Never turn an error into a value that also means "successfully empty".** A template
   that fails to parse raises; it does not return `{}`. An empty list and a broken file
   must look different to the caller.
2. **One user action = one undo chunk.** Execute, Bake and Cleanup each wrap their work
   in `maya_undo_chunk`. A bake that also removes constraints does both inside the same
   chunk so a single `Ctrl+Z` restores the scene.
3. **Read the scene, not the undo stack.** Cleanup deletes the nodes the session
   recorded; if that list is empty it would rather do nothing than guess.
4. **State you own, you also clear.** After Bake and Cleanup, `_created_constraints` is
   reset. A list of deleted node names is a lie that survives until something filters it.

---

## The Maya / Qt seams

**Undo.** `maya_undo_chunk` closes in `finally`. An exception halfway through a 30-row
loop must not leave the chunk open — Maya's undo queue gets wedged and the next action
is unrecoverable.

**Selection watching.** `on_maya_selection` is driven by a `scriptJob` created in
`__init__`, not by `itemSelectionChanged`. The job holds a bound method of the window, so
`closeEvent` kills it. Remove that kill and the next selection in Maya calls into a
deleted Qt object.

**Window lifetime.** `show_window()` finds the existing window by `objectName` among
`QApplication.topLevelWidgets()`. It does not keep a module global, because
`importlib.reload` re-executes the module body and would reset that global to `None`.
Do not reintroduce `_window`.

**Signals.** Any programmatic repopulation is wrapped in `blockSignals(True)` /
`try` / `finally: blockSignals(False)`. Repopulating a combo changes its current index,
which fires `currentIndexChanged`, which loads a template — that is how saving used to
wipe the table.

---

## Where the policy lives

| Value | File | Meaning |
|---|---|---|
| `ROOT_WORDS` | `Retargeting_lib.apply_retarget` | first word of a target name that gets a `parentConstraint` |
| `templates/` path | `RetargeterWindow.__init__` | default folder for the dropdown |
| `"RetargetToolWindow"` | `__init__.py` | identity used to find an existing window |
| `mo=offset_source` | `apply_retarget` | maintain offset, toggled by the checkbox |

Change `ROOT_WORDS` when a rig names its root something else. The matching is a first
token, not a substring: `rootx_m` matches, `foot_root_ctrl` does not.

---

## Testing

There is no automated test. The parts worth checking by hand, in this order:

1. Load a template into a namespaced scene; Execute; the count equals the row count.
2. Put a deliberate typo in one row; Execute; the dialog lists that row and the missing node.
3. Execute, then Remove with the delete checkbox off: constraints gone, objects intact.
4. Execute, then Bake: scrub, then `Ctrl+Z` once — keys gone, constraints back.
5. Save with namespaces filled; open the JSON; no prefix appears in the file.
6. Reload the template with the namespace fields empty; Execute reports every row skipped
   (proves the namespace is applied at run time, not stored).

---

## Known limits

- Two Execute presses add two constraints to the same control; Maya blends them. There is
  no duplicate guard, by choice. Undo is the escape.
- `save_template` builds a dict, so two rows with the same source keep only the last.
- Namespaces strip to the last segment: `CharA:sub:Hips` becomes `Hips`.
- A target that already carries a rig constraint will blend with the tool's constraint.
- The bake covers the playback range, not the keyed range.
