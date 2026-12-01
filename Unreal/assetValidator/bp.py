import unreal
import tool
import references
import rules
import traceback

################################# UNREAL HELPERS #################################

def _message(text):
    global _LAST_MESSAGE
    _LAST_MESSAGE = text if text else "" 

def _row_class():
    path = tool.CONFIG.get("row_data_class", "")
    if not path:
        unreal.log_error("Validation: 'row_data_class' is not configured.")
        return None
    cls = unreal.EditorAssetLibrary.load_blueprint_class(path)
    if cls is None:
        unreal.log_error(f"Validation: row data class not found at '{path}'.")
    return cls

def _rows_from(findings):
    cls = _row_class()
    if cls is None:
        raise RuntimeError(f"row data class not found: {tool.CONFIG.get('row_data_class', '')}")
    rows = []
    for finding in findings:
        row = unreal.new_object(cls)
        row.set_editor_property("asset_name", finding["asset"])
        row.set_editor_property("asset_path", finding["path"])
        row.set_editor_property("issue", finding["issue"])
        row.set_editor_property("severity", finding["severity"])
        rows.append(row)
    return rows

def _filter_info(findings, include_info):
    if include_info:
        return findings, 0
    kept = [f for f in findings if f['severity'] != rules.SEV_INFO]
    return kept, len(findings) - len(kept)

def _sort(findings):
    rank = {rules.SEV_ERROR: 0, rules.SEV_WARNING: 1, rules.SEV_INFO: 2}
    return sorted(findings, key=lambda f: (rank.get(f["severity"], 9), f["path"], f["asset"]))

################################# UNREAL NODES #################################

@unreal.uclass()
class AssetValidatorBPLibrary(unreal.BlueprintFunctionLibrary):

    @unreal.ufunction(static=True, ret=str, meta=dict(Category="Validation"))
    def last_message_bp():
        return _LAST_MESSAGE

    @unreal.ufunction(static=True, params=[str, bool], ret=unreal.Array(unreal.Object),
                      meta=dict(Category="Validation"))
    def run_validation_bp(root_path, include_info=False):
        try:
            report = tool.run(root_path)
            findings, hidden = _filter_info(report["results"], include_info) #default False
            rows = _rows_from(_sort(findings))
        except Exception as exc:
            unreal.log_error(traceback.format_exc())
            _message(f"ERROR: {type(exc).__name__}: {exc}")
            return []

        counts = rules.count_by_severity(findings)
        state = "CANCELLED" if report["cancelled"] else "complete"
        hidden_note = f", {hidden} info hidden" if hidden else ""
        _message(
            f"{state}: {report['processed']}/{report['total']} assets, "
            f"{counts[rules.SEV_ERROR]} error, {counts[rules.SEV_WARNING]} warning, "
            f"{counts[rules.SEV_INFO]} info{hidden_note}"
        )
        return rows

    @unreal.ufunction(static=True, params=[str, bool], ret=unreal.Array(unreal.Object),
                      meta=dict(Category="Validation"))
    def run_reference_checks_bp(root_path, include_info=False):
        try:
            findings, hidden = _filter_info(references.run_reference_checks(root_path), include_info)
            rows = _rows_from(_sort(findings))
        except Exception as exc:
            unreal.log_error(traceback.format_exc())
            _message(f"ERROR: {type(exc).__name__}: {exc}")
            return []
        hidden_note = f", {hidden} info hidden" if hidden else ""
        _message(f"references: {len(rows)} finding(s){hidden_note}")
        return rows

    @unreal.ufunction(static=True, params=[str, str, str], ret=bool,
                      meta=dict(Category="Validation"))
    def rename_asset_bp(folder, asset_name, new_name):
        def clean(value):
            return str(value or "").strip().strip('"').strip("'").strip()

        folder, asset_name, new_name = clean(folder), clean(asset_name), clean(new_name)
        package_path = f"{folder}/{asset_name}"

        if not new_name or new_name == asset_name:
            _message("Rename: nothing to do.")
            return False
        if any(ch in new_name for ch in "/\\.:\""):
            _message(f"Rename rejected: '{new_name}' contains an invalid character.")
            return False

        new_path = f"{folder}/{new_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(new_path):
            _message(f"Rename rejected: '{new_path}' already exists.")
            return False

        with unreal.ScopedEditorTransaction("Rename Asset"):
            unreal.EditorAssetLibrary.rename_asset(package_path, new_path)

        ok = unreal.EditorAssetLibrary.does_asset_exist(new_path)
        _message(f"Rename {'ok' if ok else 'FAILED'}: '{asset_name}' -> '{new_name}'")
        return ok