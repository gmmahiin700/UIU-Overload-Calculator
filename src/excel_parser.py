import pandas as pd
from src.database import DatabaseManager


class RoutineExcelParser:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def import_department_excel(self, file_path: str, semester_name: str, default_department: str) -> int:
        """
        Parses UIU UCAM ClassRoutine Excel files.
        Extracts Teacher1, Teacher2, and Teacher3 assignments, detects (Dropped) sections,
        and merges courses across BSCSE, BSDS, and MSCSE by faculty initial.
        """
        df = pd.read_excel(file_path)
        df.columns = [str(c).strip() for c in df.columns]

        required = {"FormalCode", "SectionName"}
        if not required.issubset(set(df.columns)):
            raise ValueError(
                f"Invalid UCAM routine format. Missing required columns: {required - set(df.columns)}"
            )

        semester_id = self.db.get_or_create_semester(semester_name)
        fallback_dept = default_department.strip().upper()
        inserted_count = 0

        with self.db.connect() as conn:
            conn.execute(
                "DELETE FROM assignments WHERE semester_id = ? AND department = ?",
                (semester_id, fallback_dept),
            )

            for _, row in df.iterrows():
                code = str(row.get("FormalCode", "")).strip()
                raw_sec = str(row.get("SectionName", "")).strip()
                if not code or code.lower() == "nan" or not raw_sec or raw_sec.lower() == "nan":
                    continue

                row_prog = str(row.get("Program", "")).strip().upper()
                dept = row_prog if row_prog in {"BSCSE", "BSDS", "MSCSE"} else fallback_dept

                status = "Dropped" if "drop" in raw_sec.lower() else "Active"
                clean_sec = raw_sec.replace("(Dropped)", "").replace("(dropped)", "").strip()

                title = str(row.get("Title", "")).strip()
                if title.lower() == "nan":
                    title = ""

                credits = 3.0
                if pd.notna(row.get("Credits")):
                    try:
                        credits = float(row.get("Credits"))
                    except ValueError:
                        credits = 3.0

                reg_count = 0
                if pd.notna(row.get("RegCount")):
                    try:
                        reg_count = int(float(row.get("RegCount")))
                    except ValueError:
                        reg_count = 0

                template_str = str(row.get("GradeSheetTemplate", "")).lower()
                if "lab" in template_str or "lab" in title.lower() or "sessional" in title.lower() or credits <= 1.5:
                    course_type = "Lab"
                else:
                    course_type = "Theory"

                teacher_slots = [
                    ("Teacher1", "Teacher1FullName"),
                    ("Teacher2", "Teacher2FullName"),
                    ("Teacher3", "Teacher3FullName"),
                ]

                for init_col, name_col in teacher_slots:
                    if init_col not in df.columns:
                        continue
                    t_init = str(row.get(init_col, "")).strip()
                    t_name = str(row.get(name_col, "")).strip() if name_col in df.columns else ""

                    if not t_init or t_init.lower() in {"nan", "none", "-", "tba"}:
                        continue
                    if t_name.lower() in {"nan", "none", "-"}:
                        t_name = t_init

                    conn.execute("""
                        INSERT INTO faculty_profiles (initial, full_name)
                        VALUES (?, ?)
                        ON CONFLICT(initial) DO UPDATE SET
                            full_name = CASE
                                WHEN excluded.full_name != excluded.initial THEN excluded.full_name
                                ELSE faculty_profiles.full_name
                            END
                    """, (t_init, t_name))

                    conn.execute("""
                        INSERT INTO assignments
                        (semester_id, faculty_initial, department, course_code, course_title,
                         section, course_type, credits, reg_count, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        semester_id, t_init, dept, code, title,
                        clean_sec, course_type, credits, reg_count, status
                    ))
                    inserted_count += 1

        return inserted_count