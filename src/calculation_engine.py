from dataclasses import dataclass, field
from typing import List, Optional
from src.database import DatabaseManager


@dataclass
class CourseSection:
    id: int
    department: str
    course_code: str
    course_title: str
    section: str
    course_type: str
    credits: float
    reg_count: int
    status: str
    classification: str = "Normal Load"
    is_overload: bool = False
    section_pay: float = 0.0


@dataclass
class CalculationResult:
    faculty_initial: str
    faculty_name: str
    designation: str
    employment_type: str
    has_phd: bool
    departments_taught: List[str]
    normal_sections: List[CourseSection] = field(default_factory=list)
    ug_overload_sections: List[CourseSection] = field(default_factory=list)
    grad_overload_sections: List[CourseSection] = field(default_factory=list)
    dropped_sections: List[CourseSection] = field(default_factory=list)
    ug_rate_applied: float = 0.0
    grad_rate_applied: float = 0.0
    ug_overload_pay: float = 0.0
    grad_overload_pay: float = 0.0
    total_calculated_pay: float = 0.0
    final_approved_pay: float = 0.0
    is_manual_override: bool = False
    override_reason: str = ""
    warnings: List[str] = field(default_factory=list)


class OverloadCalculationEngine:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def _lookup_rate(
        self,
        academic_level: str,
        employment_type: str,
        designation: str,
        has_phd: bool,
        selected_pt_rate: Optional[float],
        warnings: List[str],
    ) -> float:
        if not designation:
            warnings.append("Missing designation")
            return 0.0

        if academic_level == "GRAD" and designation == "Lecturer":
            grad_lec_rate = float(self.db.get_setting("grad_lecturer_rate", "0.0"))
            if grad_lec_rate <= 0:
                warnings.append("Graduate Lecturer rate unconfigured in Settings")
                return 0.0
            return grad_lec_rate

        with self.db.connect() as conn:
            row = conn.execute("""
                SELECT min_rate, max_rate FROM rate_table
                WHERE academic_level = ? AND employment_type = ? AND designation = ? AND has_phd = ?
            """, (academic_level, employment_type, designation, int(has_phd))).fetchone()

        if not row:
            warnings.append(f"No rate rule for {academic_level} {employment_type} {designation}")
            return 0.0

        min_r, max_r = float(row["min_rate"]), float(row["max_rate"])
        if employment_type == "Full-Time":
            return min_r

        if selected_pt_rate is None:
            warnings.append(f"Select PT {academic_level} rate (৳{min_r:,.0f}–৳{max_r:,.0f})")
            return 0.0

        if not (min_r <= selected_pt_rate <= max_r):
            warnings.append(f"PT {academic_level} rate ৳{selected_pt_rate:,.0f} outside ৳{min_r:,.0f}–৳{max_r:,.0f}")
            return 0.0

        return float(selected_pt_rate)

    def calculate_faculty(self, semester_id: int, faculty_initial: str) -> CalculationResult:
        with self.db.connect() as conn:
            prof = conn.execute(
                "SELECT * FROM faculty_profiles WHERE initial = ?", (faculty_initial,)
            ).fetchone()
            if not prof:
                raise ValueError(f"Faculty '{faculty_initial}' not found.")

            rows = conn.execute("""
                SELECT * FROM assignments
                WHERE semester_id = ? AND faculty_initial = ?
                ORDER BY CASE department WHEN 'BSCSE' THEN 1 WHEN 'BSDS' THEN 2 ELSE 3 END, course_code, section
            """, (semester_id, faculty_initial)).fetchall()

            fin = conn.execute("""
                SELECT * FROM semester_financials
                WHERE semester_id = ? AND faculty_initial = ?
            """, (semester_id, faculty_initial)).fetchone()

        result = CalculationResult(
            faculty_initial=prof["initial"],
            faculty_name=prof["full_name"],
            designation=prof["designation"] or "",
            employment_type=prof["employment_type"] or "Full-Time",
            has_phd=bool(prof["has_phd"]),
            departments_taught=sorted(list({r["department"] for r in rows})),
        )

        ug_active: List[CourseSection] = []
        grad_active: List[CourseSection] = []

        for r in rows:
            sec = CourseSection(
                id=r["id"],
                department=r["department"].upper(),
                course_code=r["course_code"],
                course_title=r["course_title"] or "",
                section=r["section"],
                course_type=r["course_type"],
                credits=float(r["credits"] or 3.0),
                reg_count=int(r["reg_count"] or 0),
                status=r["status"],
            )
            if sec.status == "Dropped":
                sec.classification = "Dropped"
                result.dropped_sections.append(sec)
            elif sec.department == "MSCSE":
                grad_active.append(sec)
            else:
                ug_active.append(sec)

        custom_theory = prof["custom_normal_theory"]
        custom_lab = prof["custom_normal_lab"]

        if custom_theory is not None or custom_lab is not None:
            allowed_t = int(custom_theory or 0)
            allowed_l = int(custom_lab or 0)
            used_t, used_l = 0, 0
            for sec in ug_active:
                if sec.course_type.lower() == "theory" and used_t < allowed_t:
                    sec.classification = "Normal Load"
                    result.normal_sections.append(sec)
                    used_t += 1
                elif sec.course_type.lower() == "lab" and used_l < allowed_l:
                    sec.classification = "Normal Load"
                    result.normal_sections.append(sec)
                    used_l += 1
                else:
                    sec.is_overload = True
                    result.ug_overload_sections.append(sec)
        else:
            ug_theories = [s for s in ug_active if s.course_type.lower() == "theory"]
            ug_labs = [s for s in ug_active if s.course_type.lower() == "lab"]

            if len(ug_theories) == 0:
                for idx, sec in enumerate(ug_labs):
                    if idx < 5:
                        sec.classification = "Normal Load"
                        result.normal_sections.append(sec)
                    else:
                        sec.is_overload = True
                        result.ug_overload_sections.append(sec)
            else:
                load_units = 0.0
                for sec in ug_theories + ug_labs:
                    unit = 1.0 if sec.course_type.lower() == "theory" else 0.5
                    if round(load_units + unit, 2) <= 3.0:
                        sec.classification = "Normal Load"
                        result.normal_sections.append(sec)
                        load_units += unit
                    else:
                        sec.is_overload = True
                        result.ug_overload_sections.append(sec)

        for idx, sec in enumerate(result.ug_overload_sections, start=1):
            sec.classification = f"Overload {idx} ({sec.course_type})"

        for idx, sec in enumerate(grad_active, start=1):
            sec.is_overload = True
            sec.classification = f"Grad Overload {idx} ({sec.course_type})"
            result.grad_overload_sections.append(sec)

        lab_multiplier = float(self.db.get_setting("lab_overload_multiplier", "0.5"))
        ug_pt_rate = fin["selected_ug_pt_rate"] if fin else None
        grad_pt_rate = fin["selected_grad_pt_rate"] if fin else None

        if result.ug_overload_sections:
            result.ug_rate_applied = self._lookup_rate(
                "UG", result.employment_type, result.designation, result.has_phd, ug_pt_rate, result.warnings
            )
            for sec in result.ug_overload_sections:
                factor = 1.0 if sec.course_type.lower() == "theory" else lab_multiplier
                sec.section_pay = round(result.ug_rate_applied * factor, 2)
                result.ug_overload_pay += sec.section_pay

        if result.grad_overload_sections:
            result.grad_rate_applied = self._lookup_rate(
                "GRAD", result.employment_type, result.designation, result.has_phd, grad_pt_rate, result.warnings
            )
            for sec in result.grad_overload_sections:
                factor = 1.0 if sec.course_type.lower() == "theory" else lab_multiplier
                sec.section_pay = round(result.grad_rate_applied * factor, 2)
                result.grad_overload_pay += sec.section_pay

        result.total_calculated_pay = round(result.ug_overload_pay + result.grad_overload_pay, 2)

        if fin and fin["manual_override_amount"] is not None:
            reason = (fin["override_reason"] or "").strip()
            if not reason:
                result.warnings.append("Manual override missing written explanation")
                result.final_approved_pay = result.total_calculated_pay
            else:
                result.is_manual_override = True
                result.override_reason = reason
                result.final_approved_pay = float(fin["manual_override_amount"])
        else:
            result.final_approved_pay = result.total_calculated_pay

        return result