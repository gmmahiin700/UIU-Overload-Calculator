import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QCheckBox, QLineEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QTabWidget,
    QGroupBox, QFormLayout, QDoubleSpinBox, QInputDialog
)
from src.database import DatabaseManager
from src.excel_parser import RoutineExcelParser
from src.calculation_engine import OverloadCalculationEngine
from src.export_manager import ExportManager

UIU_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F8FAFC;
    color: #1E293B;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}
QWidget#TopBar {
    background-color: #1E293B;
    border-bottom: 4px solid #F37021;
}
QLabel#HeaderTitle {
    color: #FFFFFF;
    font-size: 18px;
    font-weight: bold;
}
QLabel#HeaderSub {
    color: #CBD5E1;
    font-size: 12px;
}
QPushButton {
    background-color: #F37021;
    color: white;
    border: none;
    padding: 7px 14px;
    border-radius: 5px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #D95D14;
}
QPushButton#SecondaryBtn {
    background-color: #334155;
}
QPushButton#DangerBtn {
    background-color: #DC2626;
    padding: 4px 10px;
}
QGroupBox {
    font-weight: bold;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 12px;
    background-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #F37021;
    color: white;
    font-weight: bold;
    padding: 6px;
    border: none;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self.parser = RoutineExcelParser(self.db)
        self.engine = OverloadCalculationEngine(self.db)
        self.exporter = ExportManager(self.db)

        self.setWindowTitle("UIU CSE Faculty Overload & Remuneration Calculator")
        self.resize(1300, 840)
        self.setStyleSheet(UIU_STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)

        # Top Branding Bar
        top_bar = QWidget()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 10, 16, 10)

        logo_lbl = QLabel()
        logo_path = Path("assets/uiu_logo.png")
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_lbl.setPixmap(pix)
        top_layout.addWidget(logo_lbl)

        title_box = QVBoxLayout()
        t_lbl = QLabel("United International University — CSE Faculty Overload System")
        t_lbl.setObjectName("HeaderTitle")
        admin_name = self.db.get_setting("admin_name")
        admin_desig = self.db.get_setting("admin_designation")
        s_lbl = QLabel(f"Admin: {admin_name} | {admin_desig}")
        s_lbl.setObjectName("HeaderSub")
        title_box.addWidget(t_lbl)
        title_box.addWidget(s_lbl)
        top_layout.addLayout(title_box)
        top_layout.addStretch()

        top_layout.addWidget(QLabel("<font color='white'><b>Semester:</b></font>"))
        self.sem_combo = QComboBox()
        self.sem_combo.setMinimumWidth(160)
        self.sem_combo.currentIndexChanged.connect(self.refresh_all)
        top_layout.addWidget(self.sem_combo)

        new_sem_btn = QPushButton("+ New Semester")
        new_sem_btn.setObjectName("SecondaryBtn")
        new_sem_btn.clicked.connect(self.create_semester_dialog)
        top_layout.addWidget(new_sem_btn)

        root_layout.addWidget(top_bar)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs)

        self._build_upload_and_faculty_tab()
        self._build_summary_tab()
        self._build_settings_tab()

        self.load_semesters()

    def _build_upload_and_faculty_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        upload_group = QGroupBox("1. Upload Department Schedules & Filter")
        ug_layout = QHBoxLayout(upload_group)

        for dept in ["BSCSE", "BSDS", "MSCSE"]:
            btn = QPushButton(f"Upload {dept} Excel")
            btn.clicked.connect(lambda _, d=dept: self.upload_excel(d))
            ug_layout.addWidget(btn)

        ug_layout.addSpacing(25)
        ug_layout.addWidget(QLabel("<b>Filter Departments:</b>"))
        self.chk_bscse = QCheckBox("BSCSE")
        self.chk_bsds = QCheckBox("BSDS")
        self.chk_mscse = QCheckBox("MSCSE")
        for chk in (self.chk_bscse, self.chk_bsds, self.chk_mscse):
            chk.setChecked(True)
            chk.stateChanged.connect(self.refresh_all)
            ug_layout.addWidget(chk)

        ug_layout.addStretch()
        layout.addWidget(upload_group)

        fac_group = QGroupBox("2. Individual Faculty Overload & Policy Controls")
        fg_layout = QVBoxLayout(fac_group)

        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel("<b>Select Faculty:</b>"))
        self.fac_combo = QComboBox()
        self.fac_combo.setEditable(True)
        self.fac_combo.setMinimumWidth(280)
        self.fac_combo.currentIndexChanged.connect(self.load_selected_faculty)
        sel_row.addWidget(self.fac_combo)

        self.desig_combo = QComboBox()
        self.desig_combo.addItems(["", "Lecturer", "Assistant Professor", "Associate Professor", "Professor"])
        sel_row.addWidget(QLabel("Designation:"))
        sel_row.addWidget(self.desig_combo)

        self.emp_combo = QComboBox()
        self.emp_combo.addItems(["Full-Time", "Part-Time"])
        sel_row.addWidget(QLabel("Type:"))
        sel_row.addWidget(self.emp_combo)

        self.phd_chk = QCheckBox("Has PhD")
        sel_row.addWidget(self.phd_chk)

        sel_row.addWidget(QLabel("Custom Normal (Theory / Lab):"))
        self.cust_t_edit = QLineEdit()
        self.cust_t_edit.setPlaceholderText("Default (3)")
        self.cust_t_edit.setMaximumWidth(80)
        self.cust_l_edit = QLineEdit()
        self.cust_l_edit.setPlaceholderText("Default")
        self.cust_l_edit.setMaximumWidth(80)
        sel_row.addWidget(self.cust_t_edit)
        sel_row.addWidget(self.cust_l_edit)

        save_prof_btn = QPushButton("Save Policy & Recalculate")
        save_prof_btn.clicked.connect(self.save_faculty_policy)
        sel_row.addWidget(save_prof_btn)
        fg_layout.addLayout(sel_row)

        rate_row = QHBoxLayout()
        rate_row.addWidget(QLabel("Part-Time UG Rate (BDT):"))
        self.pt_ug_spin = QDoubleSpinBox()
        self.pt_ug_spin.setRange(0, 500000)
        self.pt_ug_spin.setSingleStep(500)
        rate_row.addWidget(self.pt_ug_spin)

        rate_row.addWidget(QLabel("Part-Time Grad Rate (BDT):"))
        self.pt_grad_spin = QDoubleSpinBox()
        self.pt_grad_spin.setRange(0, 500000)
        self.pt_grad_spin.setSingleStep(500)
        rate_row.addWidget(self.pt_grad_spin)

        save_fin_btn = QPushButton("Save PT Rates / Manual Override")
        save_fin_btn.setObjectName("SecondaryBtn")
        save_fin_btn.clicked.connect(self.save_financial_options)
        rate_row.addWidget(save_fin_btn)
        rate_row.addStretch()
        fg_layout.addLayout(rate_row)

        btn_row = QHBoxLayout()
        add_sec_btn = QPushButton("+ Add Course Section")
        add_sec_btn.clicked.connect(self.add_section_dialog)
        drop_sec_btn = QPushButton("Toggle Drop / Active")
        drop_sec_btn.setObjectName("SecondaryBtn")
        drop_sec_btn.clicked.connect(self.toggle_drop_section)
        del_sec_btn = QPushButton("Delete Selected Section")
        del_sec_btn.setObjectName("DangerBtn")
        del_sec_btn.clicked.connect(self.delete_section)
        btn_row.addWidget(add_sec_btn)
        btn_row.addWidget(drop_sec_btn)
        btn_row.addWidget(del_sec_btn)
        btn_row.addStretch()
        fg_layout.addLayout(btn_row)

        self.fac_table = QTableWidget(0, 9)
        self.fac_table.setHorizontalHeaderLabels([
            "ID", "Department", "Course Code", "Title", "Section", "Type", "Reg.", "Status", "Classification"
        ])
        self.fac_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        fg_layout.addWidget(self.fac_table)

        self.fac_result_lbl = QLabel("Select a faculty member to view breakdown.")
        self.fac_result_lbl.setStyleSheet("font-size: 13px; padding: 8px; background: #FEF3C7; border-radius: 5px;")
        self.fac_result_lbl.setWordWrap(True)
        fg_layout.addWidget(self.fac_result_lbl)

        layout.addWidget(fac_group)
        self.tabs.addTab(tab, "Faculty Workspace")

    def _build_summary_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_actions = QHBoxLayout()
        refresh_btn = QPushButton("Refresh Summary")
        refresh_btn.clicked.connect(self.refresh_summary_table)
        exp_xl_btn = QPushButton("Export Semester Excel (.xlsx)")
        exp_xl_btn.clicked.connect(self.export_semester_excel)
        exp_pdf_btn = QPushButton("Export Official PDF (.pdf)")
        exp_pdf_btn.clicked.connect(self.export_semester_pdf)

        top_actions.addWidget(refresh_btn)
        top_actions.addStretch()
        top_actions.addWidget(exp_xl_btn)
        top_actions.addWidget(exp_pdf_btn)
        layout.addLayout(top_actions)

        self.sum_table = QTableWidget(0, 11)
        self.sum_table.setHorizontalHeaderLabels([
            "Initial", "Faculty Name", "Designation", "Type", "Depts",
            "Normal", "UG Ovl", "Grad Ovl", "Approved Pay (BDT)", "Warnings / Notes", "Action"
        ])
        self.sum_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.sum_table)

        self.tabs.addTab(tab, "Semester Master Summary")

    def _build_settings_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        box = QGroupBox("Official Memo Metadata, Rates & 6-Signatory Footer")
        form = QFormLayout(box)

        self.set_lab_mult = QLineEdit(self.db.get_setting("lab_overload_multiplier"))
        self.set_grad_lec = QLineEdit(self.db.get_setting("grad_lecturer_rate"))
        self.set_memo_ref = QLineEdit(self.db.get_setting("memo_ref", "UIU/CSE/Extra Load/2026-11/165"))
        self.set_class_start = QLineEdit(self.db.get_setting("class_start_date", "Oct. 27, 2026"))
        self.set_memo_date = QLineEdit(self.db.get_setting("memo_date", "November 22, 2026"))

        self.set_prep_name = QLineEdit(self.db.get_setting("sig_prepared_name"))
        self.set_prep_title = QLineEdit(self.db.get_setting("sig_prepared_title"))
        self.set_chk_name = QLineEdit(self.db.get_setting("sig_checked_name"))
        self.set_chk_title = QLineEdit(self.db.get_setting("sig_checked_title"))
        self.set_rec1_name = QLineEdit(self.db.get_setting("sig_rec1_name"))
        self.set_rec1_title = QLineEdit(self.db.get_setting("sig_rec1_title"))
        self.set_rec2_name = QLineEdit(self.db.get_setting("sig_rec2_name"))
        self.set_rec2_title = QLineEdit(self.db.get_setting("sig_rec2_title"))
        self.set_reg_name = QLineEdit(self.db.get_setting("sig_reg_name"))
        self.set_reg_title = QLineEdit(self.db.get_setting("sig_reg_title"))
        self.set_app_name = QLineEdit(self.db.get_setting("sig_app_name"))
        self.set_app_title = QLineEdit(self.db.get_setting("sig_app_title"))

        form.addRow("Lab Overload Multiplier (e.g. 0.5):", self.set_lab_mult)
        form.addRow("Graduate Lecturer Rate (BDT):", self.set_grad_lec)
        form.addRow("Office Note Ref No:", self.set_memo_ref)
        form.addRow("Class Start Date Text:", self.set_class_start)
        form.addRow("Office Note Date:", self.set_memo_date)
        form.addRow("1. Prepared By (Name | Title):", self._pair(self.set_prep_name, self.set_prep_title))
        form.addRow("2. Checked By (Name | Title):", self._pair(self.set_chk_name, self.set_chk_title))
        form.addRow("3. Recommended By 1 (Head):", self._pair(self.set_rec1_name, self.set_rec1_title))
        form.addRow("4. Recommended By 2 (Dean):", self._pair(self.set_rec2_name, self.set_rec2_title))
        form.addRow("5. Registrar (Name | Title):", self._pair(self.set_reg_name, self.set_reg_title))
        form.addRow("6. Approved By (VC):", self._pair(self.set_app_name, self.set_app_title))

        save_btn = QPushButton("Save Settings")
        save_btn.clicked.connect(self.save_system_settings)
        form.addRow("", save_btn)

        layout.addWidget(box)
        layout.addStretch()
        self.tabs.addTab(tab, "Settings & Footer Signatories")

    @staticmethod
    def _pair(w1, w2):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(w1)
        h.addWidget(w2)
        return w

    def load_semesters(self):
        self.sem_combo.blockSignals(True)
        self.sem_combo.clear()
        sems = self.db.list_semesters()
        if not sems:
            self.db.get_or_create_semester("Fall 2026")
            sems = self.db.list_semesters()
        for s in sems:
            self.sem_combo.addItem(s["name"], s["id"])
        self.sem_combo.blockSignals(False)
        self.refresh_all()

    def create_semester_dialog(self):
        name, ok = QInputDialog.getText(self, "New Semester", "Enter Semester Name (e.g. Fall 24, Summer 25):")
        if ok and name.strip():
            self.db.get_or_create_semester(name.strip())
            self.load_semesters()

    def current_semester_id(self) -> int:
        return self.sem_combo.currentData()

    def current_semester_name(self) -> str:
        return self.sem_combo.currentText()

    def upload_excel(self, dept: str):
        path, _ = QFileDialog.getOpenFileName(self, f"Select {dept} Schedule Excel", "", "Excel Files (*.xlsx *.xls)")
        if not path:
            return
        try:
            count = self.parser.import_department_excel(path, self.current_semester_name(), dept)
            QMessageBox.information(self, "Import Complete", f"Imported {count} sections for {dept}.")
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Import Error", str(e))

    def get_active_dept_filters(self):
        depts = []
        if self.chk_bscse.isChecked():
            depts.append("BSCSE")
        if self.chk_bsds.isChecked():
            depts.append("BSDS")
        if self.chk_mscse.isChecked():
            depts.append("MSCSE")
        return depts

    def refresh_all(self):
        self.refresh_faculty_dropdown()
        self.refresh_summary_table()

    def refresh_faculty_dropdown(self):
        sem_id = self.current_semester_id()
        if not sem_id:
            return
        depts = self.get_active_dept_filters()
        self.fac_combo.blockSignals(True)
        self.fac_combo.clear()
        if depts:
            placeholders = ",".join("?" for _ in depts)
            with self.db.connect() as conn:
                rows = conn.execute(f"""
                    SELECT DISTINCT fp.initial, fp.full_name
                    FROM assignments a
                    JOIN faculty_profiles fp ON a.faculty_initial = fp.initial
                    WHERE a.semester_id = ? AND a.department IN ({placeholders})
                    ORDER BY fp.initial
                """, [sem_id] + depts).fetchall()
            for r in rows:
                self.fac_combo.addItem(f"{r['initial']} — {r['full_name']}", r["initial"])
        self.fac_combo.blockSignals(False)
        self.load_selected_faculty()

    def load_selected_faculty(self):
        initial = self.fac_combo.currentData()
        sem_id = self.current_semester_id()
        if not initial or not sem_id:
            self.fac_table.setRowCount(0)
            return

        with self.db.connect() as conn:
            prof = conn.execute("SELECT * FROM faculty_profiles WHERE initial = ?", (initial,)).fetchone()
            fin = conn.execute(
                "SELECT * FROM semester_financials WHERE semester_id = ? AND faculty_initial = ?",
                (sem_id, initial)
            ).fetchone()

        self.desig_combo.setCurrentText(prof["designation"] or "")
        self.emp_combo.setCurrentText(prof["employment_type"] or "Full-Time")
        self.phd_chk.setChecked(bool(prof["has_phd"]))
        self.cust_t_edit.setText("" if prof["custom_normal_theory"] is None else str(prof["custom_normal_theory"]))
        self.cust_l_edit.setText("" if prof["custom_normal_lab"] is None else str(prof["custom_normal_lab"]))
        self.pt_ug_spin.setValue(float(fin["selected_ug_pt_rate"]) if fin and fin["selected_ug_pt_rate"] else 0.0)
        self.pt_grad_spin.setValue(float(fin["selected_grad_pt_rate"]) if fin and fin["selected_grad_pt_rate"] else 0.0)

        res = self.engine.calculate_faculty(sem_id, initial)
        all_secs = res.normal_sections + res.ug_overload_sections + res.grad_overload_sections + res.dropped_sections
        self.fac_table.setRowCount(len(all_secs))
        for r_idx, s in enumerate(all_secs):
            vals = [
                str(s.id), s.department, s.course_code, s.course_title,
                s.section, s.course_type, str(s.reg_count), s.status, s.classification
            ]
            for c_idx, v in enumerate(vals):
                self.fac_table.setItem(r_idx, c_idx, QTableWidgetItem(v))

        warn_txt = f" | WARNINGS: {'; '.join(res.warnings)}" if res.warnings else ""
        self.fac_result_lbl.setText(
            f"<b>Summary for {res.faculty_name} ({res.faculty_initial}):</b> "
            f"Normal = {len(res.normal_sections)} | UG Overload = {len(res.ug_overload_sections)} (৳{res.ug_overload_pay:,.0f}) | "
            f"Grad Overload = {len(res.grad_overload_sections)} (৳{res.grad_overload_pay:,.0f}) | "
            f"<b>Final Pay = ৳{res.final_approved_pay:,.2f}</b>{warn_txt}"
        )

    def save_faculty_policy(self):
        initial = self.fac_combo.currentData()
        if not initial:
            return
        ct = float(self.cust_t_edit.text()) if self.cust_t_edit.text().strip() else None
        cl = float(self.cust_l_edit.text()) if self.cust_l_edit.text().strip() else None
        with self.db.connect() as conn:
            conn.execute("""
                UPDATE faculty_profiles
                SET designation = ?, employment_type = ?, has_phd = ?,
                    custom_normal_theory = ?, custom_normal_lab = ?
                WHERE initial = ?
            """, (self.desig_combo.currentText(), self.emp_combo.currentText(), int(self.phd_chk.isChecked()), ct, cl, initial))
        self.refresh_all()

    def save_financial_options(self):
        initial = self.fac_combo.currentData()
        sem_id = self.current_semester_id()
        if not initial:
            return
        ug_pt = self.pt_ug_spin.value() if self.pt_ug_spin.value() > 0 else None
        grad_pt = self.pt_grad_spin.value() if self.pt_grad_spin.value() > 0 else None

        override_val, ok = QInputDialog.getText(
            self, "Manual Payment Override (Optional)",
            "Leave blank to use calculated pay, or enter exact BDT override amount:"
        )
        override_amt = None
        reason = ""
        if ok and override_val.strip():
            override_amt = float(override_val.strip())
            reason, ok_r = QInputDialog.getText(
                self, "Mandatory Override Reason", "Enter written justification for manual override:"
            )
            if not ok_r or not reason.strip():
                QMessageBox.warning(self, "Required", "Manual override requires a written reason.")
                return

        with self.db.connect() as conn:
            conn.execute("""
                INSERT INTO semester_financials
                (semester_id, faculty_initial, selected_ug_pt_rate, selected_grad_pt_rate, manual_override_amount, override_reason)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(semester_id, faculty_initial) DO UPDATE SET
                    selected_ug_pt_rate = excluded.selected_ug_pt_rate,
                    selected_grad_pt_rate = excluded.selected_grad_pt_rate,
                    manual_override_amount = excluded.manual_override_amount,
                    override_reason = excluded.override_reason
            """, (sem_id, initial, ug_pt, grad_pt, override_amt, reason.strip()))
        self.refresh_all()

    def add_section_dialog(self):
        initial = self.fac_combo.currentData()
        sem_id = self.current_semester_id()
        if not initial:
            return
        dept, ok1 = QInputDialog.getItem(self, "Department", "Select Department:", ["BSCSE", "BSDS", "MSCSE"], 0, False)
        if not ok1:
            return
        code, ok2 = QInputDialog.getText(self, "Course Code", "Enter Course Code (e.g. CSE 4881):")
        if not ok2 or not code.strip():
            return
        sec, ok3 = QInputDialog.getText(self, "Section", "Enter Section (e.g. A):")
        if not ok3 or not sec.strip():
            return
        ctype, ok4 = QInputDialog.getItem(self, "Type", "Course Type:", ["Theory", "Lab"], 0, False)
        if not ok4:
            return

        with self.db.connect() as conn:
            conn.execute("""
                INSERT INTO assignments (semester_id, faculty_initial, department, course_code, section, course_type, status)
                VALUES (?, ?, ?, ?, ?, ?, 'Active')
            """, (sem_id, initial, dept, code.strip().upper(), sec.strip().upper(), ctype))
        self.refresh_all()

    def toggle_drop_section(self):
        row = self.fac_table.currentRow()
        if row < 0:
            return
        sec_id = int(self.fac_table.item(row, 0).text())
        curr_status = self.fac_table.item(row, 7).text()
        new_status = "Dropped" if curr_status == "Active" else "Active"
        with self.db.connect() as conn:
            conn.execute("UPDATE assignments SET status = ? WHERE id = ?", (new_status, sec_id))
        self.refresh_all()

    def delete_section(self):
        row = self.fac_table.currentRow()
        if row < 0:
            return
        sec_id = int(self.fac_table.item(row, 0).text())
        with self.db.connect() as conn:
            conn.execute("DELETE FROM assignments WHERE id = ?", (sec_id,))
        self.refresh_all()

    def _get_filtered_summary_results(self):
        sem_id = self.current_semester_id()
        depts = self.get_active_dept_filters()
        if not sem_id or not depts:
            return []
        placeholders = ",".join("?" for _ in depts)
        with self.db.connect() as conn:
            rows = conn.execute(f"""
                SELECT DISTINCT a.faculty_initial
                FROM assignments a
                LEFT JOIN semester_financials sf
                  ON sf.semester_id = a.semester_id AND sf.faculty_initial = a.faculty_initial
                WHERE a.semester_id = ? AND a.department IN ({placeholders})
                  AND COALESCE(sf.is_deleted_from_summary, 0) = 0
                ORDER BY a.faculty_initial
            """, [sem_id] + depts).fetchall()
        return [self.engine.calculate_faculty(sem_id, r["faculty_initial"]) for r in rows]

    def refresh_summary_table(self):
        results = self._get_filtered_summary_results()
        self.sum_table.setRowCount(len(results))
        for idx, res in enumerate(results):
            vals = [
                res.faculty_initial,
                res.faculty_name,
                f"{res.designation}{' (PhD)' if res.has_phd else ''}",
                res.employment_type,
                ", ".join(res.departments_taught),
                str(len(res.normal_sections)),
                str(len(res.ug_overload_sections)),
                str(len(res.grad_overload_sections)),
                f"৳{res.final_approved_pay:,.2f}",
                res.override_reason if res.is_manual_override else "; ".join(res.warnings),
            ]
            for c_idx, v in enumerate(vals):
                self.sum_table.setItem(idx, c_idx, QTableWidgetItem(v))

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda _, init=res.faculty_initial: self.delete_faculty_from_summary(init))
            self.sum_table.setCellWidget(idx, 10, del_btn)

    def delete_faculty_from_summary(self, faculty_initial: str):
        sem_id = self.current_semester_id()
        with self.db.connect() as conn:
            conn.execute("""
                INSERT INTO semester_financials (semester_id, faculty_initial, is_deleted_from_summary)
                VALUES (?, ?, 1)
                ON CONFLICT(semester_id, faculty_initial) DO UPDATE SET is_deleted_from_summary = 1
            """, (sem_id, faculty_initial))
        self.refresh_summary_table()

    def export_semester_excel(self):
        sem_name = self.current_semester_name()
        default_file = f"UIU_CSE_Overload_{sem_name.replace(' ', '_')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Save Excel Report", default_file, "Excel Files (*.xlsx)")
        if path:
            self.exporter.export_excel(path, sem_name, self._get_filtered_summary_results())
            QMessageBox.information(self, "Saved", f"Excel saved to:\n{path}")

    def export_semester_pdf(self):
        sem_name = self.current_semester_name()
        default_file = f"UIU_CSE_Overload_{sem_name.replace(' ', '_')}.pdf"
        path, _ = QFileDialog.getSaveFileName(self, "Save PDF Report", default_file, "PDF Files (*.pdf)")
        if path:
            self.exporter.export_pdf(path, sem_name, self._get_filtered_summary_results())
            QMessageBox.information(self, "Saved", f"PDF saved to:\n{path}")

    def save_system_settings(self):
        updates = {
            "lab_overload_multiplier": self.set_lab_mult.text().strip(),
            "grad_lecturer_rate": self.set_grad_lec.text().strip(),
            "memo_ref": self.set_memo_ref.text().strip(),
            "class_start_date": self.set_class_start.text().strip(),
            "memo_date": self.set_memo_date.text().strip(),
            "sig_prepared_name": self.set_prep_name.text().strip(),
            "sig_prepared_title": self.set_prep_title.text().strip(),
            "sig_checked_name": self.set_chk_name.text().strip(),
            "sig_checked_title": self.set_chk_title.text().strip(),
            "sig_rec1_name": self.set_rec1_name.text().strip(),
            "sig_rec1_title": self.set_rec1_title.text().strip(),
            "sig_rec2_name": self.set_rec2_name.text().strip(),
            "sig_rec2_title": self.set_rec2_title.text().strip(),
            "sig_reg_name": self.set_reg_name.text().strip(),
            "sig_reg_title": self.set_reg_title.text().strip(),
            "sig_app_name": self.set_app_name.text().strip(),
            "sig_app_title": self.set_app_title.text().strip(),
        }
        for k, v in updates.items():
            self.db.set_setting(k, v)

        sem_id = self.current_semester_id()
        if sem_id:
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE semesters SET memo_ref = ?, class_start_date = ?, memo_date = ? WHERE id = ?",
                    (updates["memo_ref"], updates["class_start_date"], updates["memo_date"], sem_id)
                )
        QMessageBox.information(self, "Saved", "Official memo details, rates, and footer signatories updated.")
        self.refresh_all()


def run_app():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())