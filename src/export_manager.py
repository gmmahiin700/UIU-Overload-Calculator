from pathlib import Path
from typing import List
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
)
from src.database import DatabaseManager
from src.calculation_engine import CalculationResult


class ExportManager:
    def __init__(self, db: DatabaseManager, logo_path: str = "assets/uiu_logo.png"):
        self.db = db
        self.logo_path = Path(logo_path)

    def _get_meta(self, semester_name: str):
        with self.db.connect() as conn:
            sem = conn.execute("SELECT * FROM semesters WHERE name = ?", (semester_name,)).fetchone()
        return {
            "institution": self.db.get_setting("institution", "United International University"),
            "dept_office": self.db.get_setting("department_office", "Office of the Head, CSE Dept."),
            "class_start": sem["class_start_date"] if sem else "Oct. 27, 2026",
            "memo_date": sem["memo_date"] if sem else "November 22, 2026",
            "memo_ref": sem["memo_ref"] if sem else "UIU/CSE/Extra Load/2026-11/165",
            "sigs": [
                ("Prepared By", self.db.get_setting("sig_prepared_name"), self.db.get_setting("sig_prepared_title")),
                ("Checked By", self.db.get_setting("sig_checked_name"), self.db.get_setting("sig_checked_title")),
                ("Recommended By", self.db.get_setting("sig_rec1_name"), self.db.get_setting("sig_rec1_title")),
                ("", self.db.get_setting("sig_rec2_name"), self.db.get_setting("sig_rec2_title")),
                ("", self.db.get_setting("sig_reg_name"), self.db.get_setting("sig_reg_title")),
                ("Approved By", self.db.get_setting("sig_app_name"), self.db.get_setting("sig_app_title")),
            ],
        }

    def export_excel(self, output_path: str, semester_name: str, results: List[CalculationResult], category_label: str = "Faculty"):
        meta = self._get_meta(semester_name)
        wb = openpyxl.Workbook()

        thin = Side(style="thin", color="000000")
        box_border = Border(left=thin, right=thin, top=thin, bottom=thin)
        header_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
        subtotal_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

        # =====================================================================
        # SHEET 1: OFFICE NOTE SUMMARY
        # =====================================================================
        ws1 = wb.active
        ws1.title = "Office Note Summary"

        ws1["A1"] = meta["institution"]
        ws1["A1"].font = Font(name="Times New Roman", size=14, bold=True)
        ws1["A2"] = meta["memo_ref"]
        ws1["A2"].font = Font(name="Times New Roman", size=10)
        ws1["A3"] = meta["dept_office"]
        ws1["A3"].font = Font(name="Times New Roman", size=11, bold=True)
        ws1["A4"] = "Office Note"
        ws1["A4"].font = Font(name="Times New Roman", size=11, bold=True, italic=True)
        ws1["A5"] = "To        : Registrar"
        ws1["A6"] = f"Subject   : Remuneration for Overload ({category_label}) in the {semester_name} (Class started {meta['class_start']})"
        ws1["A6"].font = Font(name="Times New Roman", size=11, bold=True)
        ws1["A7"] = f"Date      : {meta['memo_date']}"
        ws1["A9"] = f"The following courses have been assigned for the following {category_label} as Overload in the {semester_name}."

        ws1.merge_cells("A11:C11")
        ws1["A11"] = f"Remuneration for Overload ({category_label}) in the {semester_name}"
        ws1["A11"].font = Font(name="Times New Roman", size=12, bold=True)
        ws1["A11"].alignment = Alignment(horizontal="center", vertical="center")
        for col in ("A", "B", "C"):
            ws1[f"{col}11"].border = box_border

        headers1 = ["SL", "Faculty Name", "Remuneration (Tk.)"]
        ws1.append([])
        ws1.append(headers1)
        h_row1 = 13
        for idx in range(1, 4):
            c = ws1.cell(row=h_row1, column=idx)
            c.font = Font(name="Times New Roman", size=11, bold=True)
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = box_border

        payable = [r for r in results if r.final_approved_pay > 0 or len(r.ug_overload_sections) + len(r.grad_overload_sections) > 0]
        for sl, res in enumerate(payable, start=1):
            ws1.append([sl, res.faculty_name, res.final_approved_pay])
            r_num = ws1.max_row
            ws1.cell(row=r_num, column=1).alignment = Alignment(horizontal="center")
            ws1.cell(row=r_num, column=3).number_format = "#,##0"
            ws1.cell(row=r_num, column=3).alignment = Alignment(horizontal="right")
            for c_i in range(1, 4):
                ws1.cell(row=r_num, column=c_i).border = box_border
                ws1.cell(row=r_num, column=c_i).font = Font(name="Times New Roman", size=11)

        end_r1 = ws1.max_row
        if end_r1 >= 14:
            tot_r1 = end_r1 + 1
            ws1.cell(row=tot_r1, column=2, value="Total").font = Font(name="Times New Roman", size=11, bold=True)
            tot_c = ws1.cell(row=tot_r1, column=3, value=f"=SUM(C14:C{end_r1})")
            tot_c.font = Font(name="Times New Roman", size=11, bold=True)
            tot_c.number_format = "#,##0"
            for c_i in range(1, 4):
                ws1.cell(row=tot_r1, column=c_i).border = box_border

        sig_start1 = ws1.max_row + 4
        for idx, (role, s_name, s_title) in enumerate(meta["sigs"], start=1):
            ws1.cell(row=sig_start1, column=idx, value=role).font = Font(name="Times New Roman", size=10, bold=True)
            ws1.cell(row=sig_start1 + 3, column=idx, value=s_name).font = Font(name="Times New Roman", size=10, bold=True, underline="single")
            ws1.cell(row=sig_start1 + 4, column=idx, value=s_title).font = Font(name="Times New Roman", size=9)

        ws1.column_dimensions["A"].width = 8
        ws1.column_dimensions["B"].width = 36
        ws1.column_dimensions["C"].width = 22

        # =====================================================================
        # SHEET 2: DETAILED OVERLOAD BILL
        # =====================================================================
        ws2 = wb.create_sheet(title="Detailed Overload Sheet")
        ws2.merge_cells("A1:N1")
        ws2["A1"] = "The overload remuneration will be paid to the faculty members in 4 (Four) equal installments. Bold letters indicate overload courses."
        ws2["A1"].font = Font(name="Times New Roman", size=11, bold=True)

        headers2 = [
            "SL", "Prog.", "Course Code", "Title", "Sect.", "Cr.", "Initial",
            "Faculty Name", "Load", "Lab", "Theory", "Total Remuneration (Tk.)",
            "No of Registered Students", "Remarks"
        ]
        ws2.append(headers2)
        for c_i in range(1, len(headers2) + 1):
            c = ws2.cell(row=2, column=c_i)
            c.font = Font(name="Times New Roman", size=10, bold=True)
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = box_border

        for sl, res in enumerate(payable, start=1):
            active_secs = res.normal_sections + res.ug_overload_sections + res.grad_overload_sections
            if not active_secs:
                continue

            start_block = ws2.max_row + 1
            for idx, sec in enumerate(active_secs):
                lab_val = sec.section_pay if (sec.is_overload and sec.course_type.lower() == "lab") else ("X" if sec.is_overload else "")
                th_val = sec.section_pay if (sec.is_overload and sec.course_type.lower() == "theory") else ("X" if sec.is_overload else "")
                tot_sec = sec.section_pay if sec.is_overload else ""

                row_vals = [
                    sl if idx == 0 else "",
                    sec.department,
                    sec.course_code,
                    sec.course_title,
                    sec.section,
                    sec.credits,
                    res.faculty_initial if idx == 0 else "",
                    res.faculty_name if idx == 0 else "",
                    sec.classification,
                    lab_val,
                    th_val,
                    tot_sec,
                    sec.reg_count,
                    res.override_reason if (idx == 0 and res.is_manual_override) else "",
                ]
                ws2.append(row_vals)
                curr_r = ws2.max_row
                row_font = Font(name="Times New Roman", size=10, bold=sec.is_overload)
                for c_i in range(1, 15):
                    cell = ws2.cell(row=curr_r, column=c_i)
                    cell.font = row_font
                    cell.border = box_border
                    if c_i in (1, 2, 5, 6, 7, 10, 13):
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    elif c_i in (11, 12) and isinstance(cell.value, (int, float)):
                        cell.number_format = "#,##0"
                        cell.alignment = Alignment(horizontal="right", vertical="center")

            end_block = ws2.max_row
            if end_block > start_block:
                ws2.merge_cells(start_row=start_block, start_column=1, end_row=end_block, end_column=1)
                ws2.merge_cells(start_row=start_block, start_column=7, end_row=end_block, end_column=7)
                ws2.merge_cells(start_row=start_block, start_column=8, end_row=end_block, end_column=8)

            sub_r = ws2.max_row + 1
            ws2.merge_cells(start_row=sub_r, start_column=1, end_row=sub_r, end_column=11)
            ws2.cell(row=sub_r, column=1, value=f"Total Overload Remuneration for {res.faculty_name}")
            ws2.cell(row=sub_r, column=1).alignment = Alignment(horizontal="center")
            ws2.cell(row=sub_r, column=12, value=res.final_approved_pay)
            ws2.cell(row=sub_r, column=12).number_format = "#,##0"
            for c_i in range(1, 15):
                sc = ws2.cell(row=sub_r, column=c_i)
                sc.font = Font(name="Times New Roman", size=10, bold=True)
                sc.fill = subtotal_fill
                sc.border = box_border

        sig_start2 = ws2.max_row + 3
        sig_cols = [1, 3, 5, 8, 10, 12]
        for (role, s_name, s_title), col_pos in zip(meta["sigs"], sig_cols):
            ws2.cell(row=sig_start2, column=col_pos, value=role).font = Font(name="Times New Roman", size=10, bold=True)
            ws2.cell(row=sig_start2 + 3, column=col_pos, value=s_name).font = Font(name="Times New Roman", size=10, bold=True, underline="single")
            ws2.cell(row=sig_start2 + 4, column=col_pos, value=s_title).font = Font(name="Times New Roman", size=9)

        col_widths2 = [5, 8, 12, 34, 7, 6, 9, 24, 20, 10, 12, 16, 12, 18]
        for idx, w in enumerate(col_widths2, start=1):
            ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

        wb.save(output_path)

    def export_pdf(self, output_path: str, semester_name: str, results: List[CalculationResult], category_label: str = "Faculty"):
        meta = self._get_meta(semester_name)
        doc = SimpleDocTemplate(output_path, pagesize=landscape(A4), topMargin=22, bottomMargin=22, leftMargin=24, rightMargin=24)
        styles = getSampleStyleSheet()
        normal_s = ParagraphStyle("UIUNormal", parent=styles["Normal"], fontName="Times-Roman", fontSize=10, leading=13)
        bold_s = ParagraphStyle("UIUBold", parent=normal_s, fontName="Times-Bold")
        elements = []

        # --- PAGE 1: OFFICE NOTE SUMMARY ---
        elements.append(Paragraph(f"<b>{meta['institution']}</b>", ParagraphStyle("H1", parent=bold_s, fontSize=13)))
        elements.append(Paragraph(meta["memo_ref"], normal_s))
        elements.append(Paragraph(f"<b>{meta['dept_office']}</b>", normal_s))
        elements.append(Paragraph("<b><i>Office Note</i></b>", normal_s))
        elements.append(Spacer(1, 6))
        elements.append(Paragraph("To : Registrar", normal_s))
        elements.append(Paragraph(f"<b>Subject : Remuneration for Overload ({category_label}) in the {semester_name} (Class started {meta['class_start']})</b>", normal_s))
        elements.append(Paragraph(f"Date : {meta['memo_date']}", normal_s))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(f"The following courses have been assigned for the following {category_label} as Overload in the {semester_name}.", normal_s))
        elements.append(Spacer(1, 8))

        payable = [r for r in results if r.final_approved_pay > 0 or len(r.ug_overload_sections) + len(r.grad_overload_sections) > 0]
        sum_rows = [
            [Paragraph(f"<b>Remuneration for Overload ({category_label}) in the {semester_name}</b>", bold_s), "", ""],
            ["SL", "Faculty Name", "Remuneration (Tk.)"],
        ]
        grand_total = 0.0
        for sl, res in enumerate(payable, start=1):
            grand_total += res.final_approved_pay
            sum_rows.append([str(sl), res.faculty_name, f"{res.final_approved_pay:,.0f}"])
        sum_rows.append(["", "Total", f"{grand_total:,.0f}"])

        t1 = Table(sum_rows, colWidths=[50, 260, 140])
        t1.setStyle(TableStyle([
            ("SPAN", (0, 0), (2, 0)),
            ("ALIGN", (0, 0), (2, 0), "CENTER"),
            ("BACKGROUND", (0, 1), (2, 1), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, 0), (-1, 1), "Times-Bold"),
            ("FONTNAME", (0, 2), (-1, -2), "Times-Roman"),
            ("FONTNAME", (0, -1), (-1, -1), "Times-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
            ("ALIGN", (0, 1), (0, -1), "CENTER"),
            ("ALIGN", (2, 1), (2, -1), "RIGHT"),
        ]))
        elements.append(t1)
        elements.append(Spacer(1, 32))
        elements.append(self._build_signature_table(meta["sigs"], normal_s))

        # --- PAGE 2: DETAILED COURSE BREAKDOWN ---
        elements.append(PageBreak())
        elements.append(Paragraph(
            "<b>The overload remuneration will be paid to the faculty members in 4 (Four) equal installments. Bold letters indicate overload courses.</b>",
            normal_s
        ))
        elements.append(Spacer(1, 8))

        det_rows = [[
            "SL", "Prog.", "Code", "Title", "Sect.", "Cr.", "Init.",
            "Faculty Name", "Load", "Lab", "Theory", "Total (Tk.)", "Reg.", "Remarks"
        ]]
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]

        for sl, res in enumerate(payable, start=1):
            active_secs = res.normal_sections + res.ug_overload_sections + res.grad_overload_sections
            if not active_secs:
                continue
            start_r = len(det_rows)
            for idx, sec in enumerate(active_secs):
                lab_v = f"{sec.section_pay:,.0f}" if (sec.is_overload and sec.course_type.lower() == "lab") else ("X" if sec.is_overload else "")
                th_v = f"{sec.section_pay:,.0f}" if (sec.is_overload and sec.course_type.lower() == "theory") else ("X" if sec.is_overload else "")
                tot_v = f"{sec.section_pay:,.0f}" if sec.is_overload else ""
                det_rows.append([
                    str(sl) if idx == 0 else "",
                    sec.department,
                    sec.course_code,
                    sec.course_title[:28],
                    sec.section,
                    f"{sec.credits:.2f}",
                    res.faculty_initial if idx == 0 else "",
                    res.faculty_name if idx == 0 else "",
                    sec.classification,
                    lab_v,
                    th_v,
                    tot_v,
                    str(sec.reg_count),
                    res.override_reason if (idx == 0 and res.is_manual_override) else "",
                ])
                curr_r = len(det_rows) - 1
                font_n = "Times-Bold" if sec.is_overload else "Times-Roman"
                style_cmds.append(("FONTNAME", (0, curr_r), (-1, curr_r), font_n))

            end_r = len(det_rows) - 1
            if end_r > start_r:
                style_cmds.append(("SPAN", (0, start_r), (0, end_r)))
                style_cmds.append(("SPAN", (6, start_r), (6, end_r)))
                style_cmds.append(("SPAN", (7, start_r), (7, end_r)))

            sub_r = len(det_rows)
            det_rows.append([
                f"Total Overload Remuneration for {res.faculty_name}", "", "", "", "", "", "", "", "", "", "",
                f"{res.final_approved_pay:,.0f}", "", ""
            ])
            style_cmds.append(("SPAN", (0, sub_r), (10, sub_r)))
            style_cmds.append(("ALIGN", (0, sub_r), (10, sub_r), "CENTER"))
            style_cmds.append(("FONTNAME", (0, sub_r), (-1, sub_r), "Times-Bold"))
            style_cmds.append(("BACKGROUND", (0, sub_r), (-1, sub_r), colors.HexColor("#F1F5F9")))

        col_w2 = [22, 36, 52, 130, 30, 28, 36, 95, 82, 42, 46, 54, 28, 65]
        t2 = Table(det_rows, colWidths=col_w2, repeatRows=1)
        t2.setStyle(TableStyle(style_cmds))
        elements.append(t2)
        elements.append(Spacer(1, 28))
        elements.append(self._build_signature_table(meta["sigs"], normal_s))

        doc.build(elements)

    @staticmethod
    def _build_signature_table(sigs, style):
        roles = [Paragraph(f"<b>{r}</b>", style) for r, _, _ in sigs]
        blanks = ["", "", "", "", "", ""]
        names = [Paragraph(f"<u><b>{n}</b></u><br/>{t}", style) for _, n, t in sigs]
        sig_tbl = Table([roles, blanks, blanks, names], colWidths=[125] * 6)
        sig_tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ]))
        return sig_tbl