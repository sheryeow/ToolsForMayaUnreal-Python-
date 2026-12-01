import os
import sys
import traceback

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
    QT_API = "PySide6"
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance
    QT_API = "PySide2"

DOCK_NAME = "utilityPanelDock"

# the folder that holds LodGenerator.py, MayaUtility.py, texturedensitytool.py
UTILS_DIR = os.environ.get("UTILITY_TOOLS_PATH") or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))
if UTILS_DIR not in sys.path:
    sys.path.insert(0, UTILS_DIR)

COLOR_OK = "#047857"
COLOR_WARN = "#B45309"
COLOR_FAIL = "#DC2626"
COLOR_MUTED = "#64748B"

STATUS_COLORS = {
    "PASS": COLOR_OK, "ok": COLOR_OK,
    "WARN": COLOR_WARN, "too high": COLOR_WARN, "too low": COLOR_WARN,
    "FAIL": COLOR_FAIL, "ERROR": COLOR_FAIL,
    "no UVs": COLOR_FAIL, "zero area": COLOR_FAIL,
}


class UtilityPanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super(UtilityPanel, self).__init__(parent)
        self.setObjectName("utilityPanel")
        self.cmds = None
        self.lod = None
        self.util = None
        self.density = None
        self._build()
        self._load_tools()

    # ------------------------------------------------------------------ setup
    def _load_tools(self):
        try:
            import maya.cmds as cmds
            self.cmds = cmds
        except Exception as exc:
            self._log("Maya commands unavailable: %s" % exc, "fail")
            return

        for attr, name in (("lod", "LodGenerator"),
                           ("util", "MayaUtility"),
                           ("density", "texturedensitytool")):
            try:
                setattr(self, attr, __import__(name))
            except Exception as exc:
                self._log("%s failed to import: %s" % (name, exc), "fail")

        self._log("Loaded %s in Maya %s." % (QT_API, self._maya_version()))
        self._refresh_lod_plan()

    def _maya_version(self):
        try:
            return self.cmds.about(version=True)
        except Exception:
            return "?"

    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        head = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("Utility Panel")
        title.setStyleSheet("font-size: 15px; font-weight: 600;")
        head.addWidget(title)
        head.addStretch(1)
        self.api_label = QtWidgets.QLabel(QT_API)
        self.api_label.setStyleSheet("color: %s;" % COLOR_MUTED)
        head.addWidget(self.api_label)
        root.addLayout(head)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._build_lod_tab(), "LOD")
        self.tabs.addTab(self._build_check_tab(), "Export Check")
        self.tabs.addTab(self._build_density_tab(), "Texel Density")
        root.addWidget(self.tabs, 1)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(300)
        self.log.setFixedHeight(92)
        root.addWidget(self.log)

        self.status = QtWidgets.QLabel("Ready.")
        self.status.setStyleSheet("color: %s;" % COLOR_MUTED)
        root.addWidget(self.status)

    # ------------------------------------------------------------------ LOD tab
    def _build_lod_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Mesh:"))
        self.lod_mesh = QtWidgets.QLineEdit()
        self.lod_mesh.setPlaceholderText("pCube1")
        row.addWidget(self.lod_mesh, 1)
        self.lod_use_sel = QtWidgets.QPushButton("From Selection")
        row.addWidget(self.lod_use_sel)
        layout.addLayout(row)

        opts = QtWidgets.QHBoxLayout()
        opts.addWidget(QtWidgets.QLabel("Preset:"))
        self.lod_preset = QtWidgets.QComboBox()
        self.lod_preset.addItems(["PC (3 LODs)", "Mobile (2 LODs)"])
        opts.addWidget(self.lod_preset)
        opts.addWidget(QtWidgets.QLabel("Min faces:"))
        self.lod_min = QtWidgets.QSpinBox()
        self.lod_min.setRange(0, 10000000)
        self.lod_min.setValue(1000)
        self.lod_min.setSingleStep(500)
        opts.addWidget(self.lod_min)
        opts.addStretch(1)
        layout.addLayout(opts)

        self.lod_plan = QtWidgets.QLabel("Pick a mesh to see the LOD breakdown.")
        self.lod_plan.setWordWrap(True)
        self.lod_plan.setStyleSheet("color: %s;" % COLOR_MUTED)
        layout.addWidget(self.lod_plan)

        self.lod_generate = QtWidgets.QPushButton("Generate LODs")
        layout.addWidget(self.lod_generate)

        self.lod_table = self._table(["Level", "Faces"])
        layout.addWidget(self.lod_table, 1)

        folder_row = QtWidgets.QHBoxLayout()
        self.lod_folder = QtWidgets.QLineEdit()
        self.lod_folder.setPlaceholderText(r"D:\export\hero")
        folder_row.addWidget(QtWidgets.QLabel("Folder:"))
        folder_row.addWidget(self.lod_folder, 1)
        self.lod_export = QtWidgets.QPushButton("Export LOD files")
        self.lod_export.setEnabled(False)
        folder_row.addWidget(self.lod_export)
        layout.addLayout(folder_row)

        self._lods = []
        self.lod_use_sel.clicked.connect(self._lod_from_selection)
        self.lod_generate.clicked.connect(self._generate_lods)
        self.lod_export.clicked.connect(self._export_lods)
        self.lod_mesh.textChanged.connect(self._refresh_lod_plan)
        self.lod_preset.currentIndexChanged.connect(self._refresh_lod_plan)
        self.lod_min.valueChanged.connect(self._refresh_lod_plan)
        return page

    def _preset(self):
        if self.lod_preset.currentIndex() == 0:
            return self.lod.pc_present
        return self.lod.mobile_present

    def _lod_from_selection(self):
        meshes = self._selection_meshes()
        if meshes:
            self.lod_mesh.setText(meshes[0])
        else:
            self._log("Nothing selected.", "warn")

    def _refresh_lod_plan(self, *_):
        if not (self.cmds and self.lod):
            return
        mesh = self.lod_mesh.text().strip()
        if not mesh:
            self.lod_plan.setText("Pick a mesh to see the LOD breakdown.")
            return
        try:
            faces = self.cmds.polyEvaluate(mesh, face=True)
            preset = self._preset()
            parts = ["%s %s" % (level, format(int(round(faces * keep)), ","))
                     for level, keep in preset.items()]
            self.lod_plan.setText("Original %s faces  ->  %s"
                                  % (format(faces, ","), "  |  ".join(parts)))
        except Exception as exc:
            self.lod_plan.setText("Cannot read %s: %s" % (mesh, exc))

    def _generate_lods(self):
        if not self._ready(self.lod):
            return
        mesh = self.lod_mesh.text().strip()
        if not mesh:
            self._log("Choose a mesh first.", "warn")
            return
        lods = self._guarded(
            "Generate LODs",
            lambda: self.lod.lod_generator(mesh, self._preset(), self.lod_min.value(), False))
        self._lods = lods or []
        rows = [(name, str(self.cmds.polyEvaluate(name, face=True))) for name in self._lods]
        self._fill(self.lod_table, rows)
        self.lod_export.setEnabled(bool(self._lods))
        if self._lods:
            self._log("Created %d LOD mesh(es), no group node." % len(self._lods), "ok")
        else:
            self._log("Nothing created - see the threshold message.", "warn")
        self._status("LOD generation attempted.")

    def _export_lods(self):
        if not self._ready(self.util) or not self._lods:
            return
        folder = self.lod_folder.text().strip()
        if not folder:
            self._log("Set an export folder first.", "warn")
            return
        paths = self._guarded(
            "Export LOD files",
            lambda: self.util.export_lod_files(self._lods, folder))
        self._log("Wrote %d file(s)." % len(paths or []), "ok")
        self._status("LOD export complete.")

    # ------------------------------------------------------------------ check tab
    def _build_check_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Objects:"))
        self.chk_list = QtWidgets.QListWidget()
        self.chk_list.setMaximumHeight(74)
        row.addWidget(self.chk_list, 1)
        side = QtWidgets.QVBoxLayout()
        self.chk_use_sel = QtWidgets.QPushButton("Use Selection")
        side.addWidget(self.chk_use_sel)
        side.addStretch(1)
        row.addLayout(side)
        layout.addLayout(row)

        self.chk_strict = QtWidgets.QCheckBox("Treat moved/rotated transforms as failures")
        layout.addWidget(self.chk_strict)

        engine_row = QtWidgets.QHBoxLayout()
        engine_row.addWidget(QtWidgets.QLabel("Target engine:"))
        self.chk_engine = QtWidgets.QComboBox()
        self.chk_engine.addItems(["Unreal", "Unity"])
        engine_row.addWidget(self.chk_engine)
        engine_row.addStretch(1)
        layout.addLayout(engine_row)

        self.chk_run = QtWidgets.QPushButton("Run Checks")
        layout.addWidget(self.chk_run)

        self.chk_table = self._table(["Object", "Check", "Status", "Detail"])
        layout.addWidget(self.chk_table, 1)

        self.chk_summary = QtWidgets.QLabel("No checks run yet.")
        layout.addWidget(self.chk_summary)

        row2 = QtWidgets.QHBoxLayout()
        self.chk_path = QtWidgets.QLineEdit("")
        row2.addWidget(QtWidgets.QLabel("FBX:"))
        row2.addWidget(self.chk_path, 1)
        layout.addLayout(row2)

        row3 = QtWidgets.QHBoxLayout()
        self.chk_force = QtWidgets.QCheckBox("Export even if checks fail")
        row3.addWidget(self.chk_force)
        row3.addStretch(1)
        self.chk_export = QtWidgets.QPushButton("Export FBX")
        row3.addWidget(self.chk_export)
        layout.addLayout(row3)

        self.chk_use_sel.clicked.connect(self._fill_check_list)
        self.chk_run.clicked.connect(self._run_checks)
        self.chk_export.clicked.connect(self._export)
        return page

    def _fill_check_list(self, *_):
        self.chk_list.clear()
        for mesh in self._selection_meshes():
            self.chk_list.addItem(mesh)

    def _checked_objects(self):
        return [self.chk_list.item(i).text() for i in range(self.chk_list.count())]

    def _engine(self):
        return self.chk_engine.currentText().lower()

    def _run_checks(self):
        if not self._ready(self.util):
            return
        objects = self._checked_objects() or self._selection_meshes()
        if not objects:
            self._log("Select meshes first.", "warn")
            return

        rows, failures, warnings = [], 0, 0
        for obj in objects:
            try:
                ngons = self.util.check_ngon(obj) or []
            except Exception as exc:
                rows.append((obj, "n-gons", "ERROR", str(exc)))
                failures += 1
                continue
            if ngons:
                rows.append((obj, "n-gons", "FAIL", "%d face(s)" % len(ngons)))
                failures += 1
            else:
                rows.append((obj, "n-gons", "PASS", ""))

            try:
                errors, warns = self.util.check_transform(obj, strict=self.chk_strict.isChecked())
            except Exception as exc:
                rows.append((obj, "transforms", "ERROR", str(exc)))
                failures += 1
                continue
            for message in errors:
                rows.append((obj, "transforms", "FAIL", message))
                failures += 1
            for message in warns:
                rows.append((obj, "transforms", "WARN", message))
                warnings += 1
            if not errors and not warns:
                rows.append((obj, "transforms", "PASS", "identity"))

            if self._engine() == "unity":
                namespace = getattr(self.util, "check_namespace", None)
                if namespace is None:
                    rows.append((obj, "namespace", "ERROR", "check_namespace not installed"))
                    failures += 1
                    continue
                try:
                    hits = namespace([obj])
                except Exception as exc:
                    rows.append((obj, "namespace", "ERROR", str(exc)))
                    failures += 1
                    continue
                if hits:
                    for message in hits:
                        rows.append((obj, "namespace", "WARN", message))
                        warnings += 1
                else:
                    rows.append((obj, "namespace", "PASS", ""))

        self._fill(self.chk_table, rows)
        self.chk_summary.setText("%d object(s) - %d failure(s) - %d warning(s)"
                                 % (len(objects), failures, warnings))
        self._log("Checks: %d failure(s), %d warning(s)." % (failures, warnings),
                  "ok" if not failures else "warn")

    def _export(self):
        if not self._ready(self.util):
            return
        path = self.chk_path.text().strip()
        if not path:
            self._log("Set an FBX path first.", "warn")
            return
        result = self._guarded("Export",
                               lambda: self.util.export_selected_fbx(path, self.chk_force.isChecked()))
        if result:
            self._log("Exported %s" % result, "ok")
        else:
            self._log("Export returned nothing - see the warnings above.", "fail")

    # ------------------------------------------------------------------ density tab
    def _build_density_tab(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Meshes:"))
        self.den_list = QtWidgets.QListWidget()
        self.den_list.setMaximumHeight(64)
        row.addWidget(self.den_list, 1)
        self.den_use_sel = QtWidgets.QPushButton("Use Selection")
        row.addWidget(self.den_use_sel)
        layout.addLayout(row)

        opts = QtWidgets.QHBoxLayout()
        opts.addWidget(QtWidgets.QLabel("Texture:"))
        self.den_res = QtWidgets.QComboBox()
        self.den_res.addItems(["512", "1024", "2048", "4096", "Custom"])
        self.den_res.setCurrentText("2048")
        opts.addWidget(self.den_res)
        self.den_w = QtWidgets.QSpinBox()
        self.den_w.setRange(4, 16384)
        self.den_w.setValue(2048)
        self.den_h = QtWidgets.QSpinBox()
        self.den_h.setRange(4, 16384)
        self.den_h.setValue(2048)
        opts.addWidget(self.den_w)
        opts.addWidget(QtWidgets.QLabel("x"))
        opts.addWidget(self.den_h)
        opts.addSpacing(10)
        opts.addWidget(QtWidgets.QLabel("Target px/cm:"))
        self.den_min = QtWidgets.QDoubleSpinBox()
        self.den_min.setRange(0.1, 1000.0)
        self.den_min.setValue(5.0)
        self.den_max = QtWidgets.QDoubleSpinBox()
        self.den_max.setRange(0.1, 10000.0)
        self.den_max.setValue(25.0)
        opts.addWidget(self.den_min)
        opts.addWidget(QtWidgets.QLabel("-"))
        opts.addWidget(self.den_max)
        opts.addStretch(1)
        layout.addLayout(opts)

        self.den_run = QtWidgets.QPushButton("Analyze Selection")
        layout.addWidget(self.den_run)

        self.den_table = self._table(["Object", "Area cm2", "UV area", "px/cm", "Verdict"])
        layout.addWidget(self.den_table, 1)

        self.den_summary = QtWidgets.QLabel("No analysis yet.")
        layout.addWidget(self.den_summary)

        self.den_use_sel.clicked.connect(self._fill_density_list)
        self.den_run.clicked.connect(self._run_density)
        self.den_res.currentIndexChanged.connect(self._sync_resolution)
        self._sync_resolution()
        return page

    def _sync_resolution(self, *_):
        custom = self.den_res.currentText() == "Custom"
        self.den_w.setEnabled(custom)
        self.den_h.setEnabled(custom)
        if not custom:
            size = int(self.den_res.currentText())
            self.den_w.setValue(size)
            self.den_h.setValue(size)

    def _fill_density_list(self, *_):
        self.den_list.clear()
        for mesh in self._selection_meshes():
            self.den_list.addItem(mesh)

    def _run_density(self):
        if not self._ready(self.density):
            return
        objects = [self.den_list.item(i).text() for i in range(self.den_list.count())]
        objects = objects or self._selection_meshes()
        if not objects:
            self._log("Select meshes first.", "warn")
            return

        rows, values, errors = [], [], 0
        for obj in objects:
            result = self._guarded(
                "Density " + obj,
                lambda o=obj: self.density.cal_density(
                    o, self.den_w.value(), self.den_h.value(),
                    self.den_min.value(), self.den_max.value()))
            if not result:
                errors += 1
                continue
            if result["density"] is None:
                errors += 1
                rows.append((obj, "-", "-", "-", result["verdict"]))
                continue
            values.append(result["density"])
            rows.append((obj, "%.1f" % result["area_cm2"], "%.4f" % result["uv_area"],
                         "%.1f" % result["density"], result["verdict"]))
        self._fill(self.den_table, rows)
        if values:
            self.den_summary.setText(
                "avg %.1f px/cm - min %.1f - max %.1f - %d error(s)"
                % (sum(values) / len(values), min(values), max(values), errors))
        else:
            self.den_summary.setText("No usable meshes (%d error(s))." % errors)

    # ------------------------------------------------------------------ shared
    def _table(self, headers):
        table = QtWidgets.QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        header = table.horizontalHeader()
        header.setStretchLastSection(True)
        for column in range(len(headers) - 1):
            header.setSectionResizeMode(column, QtWidgets.QHeaderView.ResizeToContents)
        return table

    def _fill(self, table, rows):
        table.setRowCount(0)
        for cells in rows:
            index = table.rowCount()
            table.insertRow(index)
            for column, text in enumerate(cells):
                item = QtWidgets.QTableWidgetItem(str(text))
                color = STATUS_COLORS.get(str(text))
                if color:
                    item.setForeground(QtGui.QBrush(QtGui.QColor(color)))
                table.setItem(index, column, item)

    def _selection_meshes(self):
        if not self.cmds:
            return []
        try:
            return self.cmds.ls(selection=True, dag=True, type="mesh") or []
        except Exception:
            return []

    def _first(self, node_type):
        try:
            nodes = self.cmds.ls(type=node_type) or []
            return nodes[0] if nodes else ""
        except Exception:
            return ""

    def _ready(self, module):
        if module is None:
            self._log("That tool module did not load - see the log at startup.", "fail")
            return False
        return True

    def _guarded(self, label, fn):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            return fn()
        except Exception as exc:
            self._log("%s failed: %s: %s" % (label, type(exc).__name__, exc), "fail")
            traceback.print_exc()
            return None
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

    def _log(self, message, level="info"):
        prefix = {"fail": "! ", "warn": "? "}.get(level, "")
        self.log.appendPlainText(prefix + str(message))

    def _status(self, text):
        self.status.setText(text)


def main():
    """Dock the panel into Maya and return it."""
    from maya import OpenMayaUI as omui

    pointer = omui.MQtUtil.mainWindow()
    if not pointer:
        raise RuntimeError("No Maya main window found.")
    main_window = wrapInstance(int(pointer), QtWidgets.QWidget)

    dock = main_window.findChild(QtWidgets.QDockWidget, DOCK_NAME)
    if dock is None:
        dock = QtWidgets.QDockWidget("Utility Panel", main_window)
        dock.setObjectName(DOCK_NAME)
        dock.setWidget(UtilityPanel())
        dock.setAllowedAreas(QtCore.Qt.LeftDockWidgetArea | QtCore.Qt.RightDockWidgetArea)
        main_window.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
    dock.show()
    dock.raise_()
    return dock
