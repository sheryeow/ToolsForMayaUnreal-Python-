from PySide6 import QtWidgets, QtCore
import os
from . import Retargeting_lib as lib 
from contextlib import contextmanager
import maya.cmds as cmds


@contextmanager
def maya_undo_chunk(chunk_name="Script Execution"):
    """Context manager to wrap any block of code inside a single Maya undo chunk."""
    cmds.undoInfo(openChunk=True, chunkName=chunk_name)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)

class RetargeterWindow(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Animation Retargeter v1.0 (PySide6)")
        self.setMinimumSize(1000, 800)
        self.setObjectName("RetargetToolWindow")


        # Main Layout
        self.main_layout = QtWidgets.QVBoxLayout(self)

        dropdown_group = QtWidgets.QGroupBox("Load Mapping Templates")
        dropdown_layout = QtWidgets.QHBoxLayout(dropdown_group)

        self.btn_change_dir = QtWidgets.QPushButton("Set Directory")
        self.btn_change_dir.setToolTip("Change the folder where the template exist")
        
        dropdown_layout.addWidget(self.btn_change_dir)

        dropdown_layout.addWidget(QtWidgets.QLabel("Pairing:"))
        self.combo_source = QtWidgets.QComboBox()
        dropdown_layout.addWidget(self.combo_source)
        
        current_dir = os.path.dirname(__file__)
        self.current_template_path = os.path.join(current_dir, "templates")
        self.btn_change_dir.clicked.connect(self.change_template_directory)
        self.refresh_dropdowns()
        self.main_layout.addWidget(dropdown_group)

        # table
        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Source", "Target"])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.main_layout.addWidget(self.table)

        edit_layout = QtWidgets.QHBoxLayout()
        self.btn_add_row = QtWidgets.QPushButton("Add Row")
        self.btn_clear = QtWidgets.QPushButton("Clear Table")

        # toggle to for auto fill feature which allow user to click the box and click the controller to fill it
        self.auto_fill_cb = QtWidgets.QCheckBox("Auto Fill selection from Maya")
        self.auto_fill_cb.setChecked(False)

        edit_layout.addWidget(self.btn_add_row)
        edit_layout.addWidget(self.btn_clear)
        edit_layout.addWidget(self.auto_fill_cb)


        # Namespace
        namespace_group = QtWidgets.QGroupBox("Namespaces(Optional)")
        namespace_layout = QtWidgets.QHBoxLayout(namespace_group)
        # Source
        namespace_layout.addWidget(QtWidgets.QLabel("Source Namespace"))
        self.source_namespace = QtWidgets.QLineEdit()
        self.source_namespace.setPlaceholderText("eg. Char_A: or None")
        self.btn_grab_source = QtWidgets.QPushButton("Pick")
        self.btn_grab_source.setToolTip("Use the namespace of the selected object")
        namespace_layout.addWidget(self.source_namespace)
        namespace_layout.addWidget(self.btn_grab_source)
        #Target
        namespace_layout.addWidget(QtWidgets.QLabel("Target Namespace"))
        self.target_namespace = QtWidgets.QLineEdit()
        self.target_namespace.setPlaceholderText("eg. Char_A: or None")
        namespace_layout.addWidget(self.target_namespace)
        self.btn_grab_target = QtWidgets.QPushButton("Pick")
        self.btn_grab_target.setToolTip("Use the namespace of the selected object")
        namespace_layout.addWidget(self.btn_grab_target)
        # Grab namespace from anything selected
        self.main_layout.addWidget(namespace_group)

        #connect self grab to function
        self.btn_grab_source.clicked.connect(
            lambda: self.grab_namespace_func(self.source_namespace))
        self.btn_grab_target.clicked.connect(
            lambda: self.grab_namespace_func(self.target_namespace))

        # save button to export template

        self.btn_save_temp = QtWidgets.QPushButton("Save Column as Template")
        edit_layout.addWidget(self.btn_save_temp)
        self.btn_save_temp.clicked.connect(self.save_template)

        self.main_layout.addLayout(edit_layout)

        #Divider
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.main_layout.addWidget(line)

        exe_layout = QtWidgets.QHBoxLayout()
        self.btn_execute = QtWidgets.QPushButton("Execute Constraints")
        self._created_constraints = []
        self._sel_job = None
        self.btn_execute.setMinimumHeight(40)
        self.cb_offset = QtWidgets.QCheckBox("Maintain Offset")
        self.cb_offset.setChecked(True)
        
        exe_layout.addWidget(self.btn_execute, 3) 
        exe_layout.addWidget(self.cb_offset, 1)
        self.main_layout.addLayout(exe_layout)

        # Bake Button
        self.btn_bake = QtWidgets.QPushButton("Bake Animation")
        self.btn_bake.setToolTip("Bake animation, and then remove all constraint.")
        self.main_layout.addWidget(self.btn_bake)

        # Cleanup
        cleanup_layout = QtWidgets.QHBoxLayout()
        self.btn_delete_const = QtWidgets.QPushButton("Remove Constraints")
        self.btn_delete_const.setToolTip("Remove the constraints this session created, without baking.")
        self.cb_delete_src = QtWidgets.QCheckBox("Delete Source Assets?")
        
        cleanup_layout.addWidget(self.btn_delete_const)
        cleanup_layout.addWidget(self.cb_delete_src)
        self.main_layout.addLayout(cleanup_layout)

        # Signal
        self.btn_add_row.clicked.connect(lambda: self.table.insertRow(self.table.rowCount()))
        self.btn_clear.clicked.connect(lambda: self.table.setRowCount(0))
        self.btn_execute.clicked.connect(self.run_retarget)
        self.btn_bake.clicked.connect(self.run_bake)
        self.btn_delete_const.clicked.connect(self.run_cleanup)

        self.combo_source.currentIndexChanged.connect(self.load_template)
        self.load_template()
        self._sel_job = cmds.scriptJob(
            event=["SelectionChanged", self.on_maya_selection])

    #Logic
    @staticmethod
    def _short_name(name):
        """Drop any namespace prefix: 'mixamorig:Hips' -> 'Hips'."""
        return name.rsplit(":", 1)[-1]

    def change_template_directory(self):
        new_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Template Directory", self.current_template_path)
        if new_path:
            self.current_template_path = new_path
            self.refresh_dropdowns()
            self.load_template()

    def load_template(self):
        file_name = self.combo_source.currentText()        
        full_path = os.path.join(self.current_template_path, file_name)
        if not os.path.isfile(full_path):
            self.table.setRowCount(0)
            return 
        try:
            data = lib.parse_json_file(full_path) #open the file
        except(OSError, ValueError) as exc:
            QtWidgets.QMessageBox.critical(self, "Could not load template", str(exc))
            self.table.setRowCount(0)
            return

        self.table.setRowCount(0) #reset everything to 0 first

        if isinstance(data, dict): #parse the data into the table
            self.table.setRowCount(len(data))
            for row, (source_name, target_name) in enumerate(data.items()):
                source_item = QtWidgets.QTableWidgetItem(str(source_name))
                target_item = QtWidgets.QTableWidgetItem(str(target_name))
                self.table.setItem(row,0,source_item)
                self.table.setItem(row,1,target_item)

    def refresh_dropdowns(self):
        self.combo_source.blockSignals(True)
        try:
            self.combo_source.clear()
            files = lib.get_list_file(self.current_template_path)
            if files:
                self.combo_source.addItems(files)
            else:
                self.combo_source.addItem("No JSON files found")
        finally:
            self.combo_source.blockSignals(False)


    def run_cleanup(self):
        sources = [source for source, _ in self.collect_pairs()]
        with maya_undo_chunk("Retarget: cleanup"):
            lib.remove_constraint(self._created_constraints)
            if self.cb_delete_src.isChecked():
                lib.delete_obj(sources)
        self._created_constraints = []
        QtWidgets.QMessageBox.information(self, "Done", "Cleanup complete.")

    def run_retarget(self):
        pairs = self.collect_pairs()
        if not pairs:
            QtWidgets.QMessageBox.warning(self, "Empty", "No valid pairs in the table.")
            return
        with maya_undo_chunk("Retarget: create constraints"):
            created, skipped = lib.apply_retarget(pairs, self.cb_offset.isChecked())
            self._created_constraints.extend(created)

        message = f"{len(created)} constraint(s) created."
        if skipped:
            lines = [f"{s} -> {t}  ({why} not in scene)" for s, t, why in skipped]
            message += "\n\nSkipped:\n" + "\n".join(lines)
        QtWidgets.QMessageBox.information(self, "Success", message)

    def run_qualifier(self, name, namespace):
            """prefix short name with namespace"""
            if not namespace:
                return name
            ns = namespace if namespace.endswith(":") else namespace + ":"
            return name if name.startswith(ns) else ns + name

    def collect_pairs(self):
        src_ns = self.source_namespace.text().strip()
        tgt_ns = self.target_namespace.text().strip()

        pairs = []

        for r in range(self.table.rowCount()):
            s_item, t_item = self.table.item(r, 0), self.table.item(r,1)
            if not (s_item and t_item):
                continue
            src, tgt = s_item.text().strip(), t_item.text().strip()
            if src and tgt:
                pairs.append((self.run_qualifier(src, src_ns), self.run_qualifier(tgt, tgt_ns)))
        return pairs
             
    def run_bake(self):
        targets = [target for _, target in self.collect_pairs()]
        if not targets:
            QtWidgets.QMessageBox.warning(self, "Empty", "No valid pairs in the table.")
            return
        try:
            with maya_undo_chunk("Retarget: bake Animation"):
                lib.bake_anim(targets)
                lib.remove_constraint(self._created_constraints) # remove constraint after baking
        except ValueError as exc:
            QtWidgets.QMessageBox.critical(self, "Bake failed", str(exc))
            return
        self._created_constraints = []  # clean up   
        QtWidgets.QMessageBox.information(self, "Success", "Bake complete.")

    def save_template(self):
        # take column data and parse into save location as json file
        pairs = self.collect_pairs()
        pair_data = {self._short_name(src): self._short_name(tgt) for src, tgt in pairs}
        if not pair_data:
            QtWidgets.QMessageBox.warning(self, "Empty Data", "No mapping data found to save.")
            return 
        
        # prompt user for filename
        file_path, _= QtWidgets.QFileDialog.getSaveFileName(self, "Save Template", self.current_template_path, "JSON Files(*.json)")
        if file_path:
            folder = os.path.dirname(file_path)
            name = os.path.basename(file_path)
            try:
                save_path = lib.save_json_file(pair_data, folder, name)
            except(OSError,ValueError)as exc:
                QtWidgets.QMessageBox.critical(self, "Saved Failed", str(exc))
                return
            self.current_template_path = folder
            self.refresh_dropdowns()
            QtWidgets.QMessageBox.information(self, "Success",f"Template saved to: {save_path}")

    def grab_namespace_func(self, line_edit):
        selection = lib.click_target()
        if not selection:
            QtWidgets.QMessageBox.warning(self, "Selection Error", "Select an object")
            return
        #extract namespace from name
        if ":" in selection:
            line_edit.setText(selection.rsplit(":", 1)[0] + ":")
        else:
            QtWidgets.QMessageBox.warning(self, "Selected object has no namespace", "Select an object with namespace to use this function")
        

    def on_maya_selection(self):
        if not self.auto_fill_cb.isChecked():
            return 
        node = lib.click_target()
        row, col = self.table.currentRow(),self.table.currentColumn()
        if not node or row < 0 or col < 0:
            return

        self.table.blockSignals(True)
        try:
            self.table.setItem(row, col, QtWidgets.QTableWidgetItem(node))

        finally:
            self.table.blockSignals(False)

    def closeEvent(self, event):
        if self._sel_job:
            cmds.scriptJob(kill=self._sel_job, force=True)
            self._sel_job = None
        super().closeEvent(event)