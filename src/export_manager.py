from pathlib import Path
from typing import List
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
from src.database import DatabaseManager
from src.calculation_engine import CalculationResult


class ExportManager:
    def __init__(self, db: DatabaseManager, logo_path: str = "assets/uiu_logo.png"):
        self.db = db
        self.logo_path = Path(logo_path)

    def _get_credentials(self):
        return {
            "name": self.db.get_setting("admin_name", "Golam Mostofa Mahin"),
            "designation": self.db.get_setting("admin_designation", "Assistant Executive, Program Office, CSE"),
            "institution": self.db.get_setting("institution", "United International University (UIU)"),
        }

    def export_excel(self, output_path: str, semester_name: str, results: List[CalculationResult]):
        creds = self._get_credentials()
        wb = openpyxl.Workbook()

        # Sheet 1: Master Summary
        ws_sum = wb.active
        ws_sum.title = "Semester Summary"

        uiu_orange = PatternFill(start_color="F37021", end_color="F37021", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=11)
        title_font = Font(color="1E293B", bold=True, size=14)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )

        ws_sum["A1"] = f"{creds['institution']} - CSE Program Office"
        ws_sum["A1"].font = title_font
        ws_sum["A2"] = f"Faculty Overload & Remuneration Summary — {semester_name}"
        ws_sum["A2"].font = Font(bold=True, size=11, color="475569")

        headers = [
            "Initial", "Faculty Name", "Designation", "Type", "PhD",
            "Departments", "Normal Secs", "UG Overload", "Grad Overload",
            "UG Pay (BDT)", "Grad Pay (BDT)", "Final Approved Pay (BDT)", "Remarks / Override Reason"
        ]
        ws_sum.append([])
        ws_sum.append(headers)

        header_row = 4
        for col_idx in range(1, len(headers) + 1):
            cell = ws_sum.cell(row=header_row, column=col_idx)
            cell.fill = uiu_orange
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        for res in results:
            row_data = [
                res.faculty_initial,
                res.faculty_name,
                res.designation,
                res.employment_type,
                "Yes" if res.has_phd else "No",
                ", ".join(res.departments_taught),
                len(res.normal_sections),
                len(res.ug_overload_sections),
                len(res.grad_overload_sections),
                res.ug_overload_pay,
                res.grad_overload_pay,
                res.final_approved_pay,
                res.override_reason if res.is_manual_override else "; ".join(res.warnings),
            ]
            ws_sum.append(row_data)
            curr_row = ws_sum.max_row
            for col_idx in range(1, len(headers) + 1):
                c = ws_sum.cell(row=curr_row, column=col_idx)
                c.border = thin_border
                if col_idx in (10, 11, 12):
                    c.number_format = '#,##0.00'

        # Grand Total Row with Excel Formula
        end_data_row = ws_sum.max_row
        if end_data_row >= 5:
            total_row = end_data_row + 1
            ws_sum.cell(row=total_row, column=2, value="GRAND TOTAL").font = Font(bold=True)
            for col_letter, col_idx in [("J", 10), ("K", 11), ("L", 12)]:
                cell = ws_sum.cell(row=total_row, column=col_idx)
                cell.value = f"=SUM({col_letter}5:{col_letter}{end_data_row})"
                cell.font = Font(bold=True)
                cell.number_format = '#,##0.00'

        # Official Signature Footer
        sig_row = ws_sum.max_row + 3
        ws_sum.cell(row=sig_row, column=1, value=f"Prepared By: {creds['name']}").font = Font(bold=True)
        ws_sum.cell(row=sig_row + 1, column=1, value=f"{creds['designation']}, {creds['institution']}")

        # Sheet 2: Detailed Course Breakdown
        ws_det = wb.create_sheet(title="Detailed Course Breakdown")
        det_headers = [
            "Initial", "Faculty Name", "Department", "Course Code", "Course Title",
            "Section", "Type", "Credits", "Status", "Load Classification"
        ]
        ws_det.append(det_headers)
        for col_idx in range(1, len(det_headers) + 1):
            c = ws_det.cell(row=1, column=col_idx)
            c.fill = uiu_orange
            c.font = header_font

        for res in results:
            all_secs = (
                res.normal_sections + res.ug_overload_sections +
                res.grad_overload_sections + res.dropped_sections
            )
            for s in all_secs:
                ws_det.append([
                    res.faculty_initial, res.faculty_name, s.department, s.course_code,
                    s.course_title, s.section, s.course_type, s.credits, s.status, s.classification
                ])

        # Auto-fit columns
        for sheet in [ws_sum, ws_det]:
            for col in sheet.columns:
                max_len = max((len(str(cell.value or "")) for cell in col), default=10)
                sheet.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

        wb.save(output_path)

    def export_pdf(self, output_path: str, semester_name: str, results: List[CalculationResult]):
        creds = self._get_credentials()
        doc = SimpleDocTemplate(output_path, pagesize=landscape(A4), topMargin=24, bottomMargin=24)
        styles = getSampleStyleSheet()
        elements = []

        if self.logo_path.exists():
            img = RLImage(str(self.logo_path), width=55, height=55)
            elements.append(img)

        elements.append(Paragraph(f"<b>{creds['institution']} — Department of CSE</b>", styles["Title"]))
        elements.append(Paragraph(f"Faculty Overload & Remuneration Report ({semester_name})", styles["Heading2"]))
        elements.append(Spacer(1, 10))

        table_data = [[
            "Initial", "Faculty Name", "Designation", "Type", "Depts",
            "Normal", "UG Ovl", "Grad Ovl", "Total Approved (BDT)"
        ]]
        grand_total = 0.0
        for res in results:
            grand_total += res.final_approved_pay
            table_data.append([
                res.faculty_initial,
                res.faculty_name,
                f"{res.designation}{' (PhD)' if res.has_phd else ''}",
                res.employment_type,
                ",".join(res.departments_taught),
                str(len(res.normal_sections)),
                str(len(res.ug_overload_sections)),
                str(len(res.grad_overload_sections)),
                f"{res.final_approved_pay:,.2f}",
            ])

        table_data.append(["", "GRAND TOTAL", "", "", "", "", "", "", f"{grand_total:,.2f}"])

        t = Table(table_data, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F37021")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FEF3C7")),
            ("ALIGN", (5, 1), (-1, -1), "RIGHT"),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 24))

        elements.append(Paragraph(f"<b>Prepared By:</b> {creds['name']}", styles["Normal"]))
        elements.append(Paragraph(f"{creds['designation']}, {creds['institution']}", styles["Normal"]))
        doc.build(elements)