import pandas as pd
from src.database import DatabaseManager


class RoutineExcelParser:
    def __init__(self, db: DatabaseManager):
        self.db = db

    @staticmethod
    def _normalize_col(col_name: str) -> str:
        return str(col_name).strip().lower().replace("_", " ")

    def import_department_excel(self, file_path: str, semester_name: str, department: str) -> int:
        """
        Reads a department Excel routine (BSCSE, BSDS, or MSCSE) and merges courses
        by Faculty Initials into SQLite.
        """
        df = pd.read_excel(file_path)
        df.columns = [self._normalize_col(c) for c in df.columns]

        # Flexible column mapping for UIU routine spreadsheets
        col_map = {
            "initial": next((c for c in df.columns if "initial" in c or "short" in c), None),
            "name": next((c for c in df.columns if "faculty" in c and "initial" not in c or "teacher" in c or "name" in c), None),
            "code": next((c for c in df.columns if "code" in c or "course" in c and "title" not in c), None),
            "title": next((c for c in df.columns if "title" in c), None),
            "section": next((c for c in df.columns if "sec" in c), None),
            "credit": next((c for c in df.columns if "cred" in c or "cr" == c), None),
            "type": next((c for c in df.columns if "type" in c), None),
        }

        if not col_map["code"] or not col_map["section"]:
            raise ValueError("Excel must contain at least Course Code and Section columns.")

        semester_id = self.db.get_or_create_semester(semester_name)
        dept_clean = department.strip().upper()
        inserted_count = 0

        with self.db.connect() as conn:
            # Clear previous import for this exact semester + department so re-uploads stay clean
            conn.execute(
                "DELETE FROM assignments WHERE semester_id = ? AND department = ?",
                (semester_id, dept_clean),
            )

            for _, row in df.iterrows():
                code = str(row.get(col_map["code"], "")).strip()
                section = str(row.get(col_map["section"], "")).strip()
                if not code or code.lower() == "nan" or not section or section.lower() == "nan":
                    continue

                raw_name = str(row.get(col_map["name"], "")).strip() if col_map["name"] else ""
                raw_init = str(row.get(col_map["initial"], "")).strip().upper() if col_map["initial"] else ""

                if raw_name.lower() == "nan":
                    raw_name = ""
                if raw_init.lower() == "nan":
                    raw_init = ""

                # Fallback if spreadsheet only has Name or only Initials
                if not raw_init and raw_name:
                    raw_init = "".join([part[0] for part in raw_name.split() if part]).upper()
                if not raw_name and raw_init:
                    raw_name = raw_init
                if not raw_init:
                    continue

                title = str(row.get(col_map["title"], "")).strip() if col_map["title"] else ""
                if title.lower() == "nan":
                    title = ""

                credits = 3.0
                if col_map["credit"] and pd.notna(row.get(col_map["credit"])):
                    try:
                        credits = float(row.get(col_map["credit"]))
                    except ValueError:
                        credits = 3.0

                # Auto-detect Theory vs Lab
                c_type = "Theory"
                if col_map["type"] and pd.notna(row.get(col_map["type"])):
                    val = str(row.get(col_map["type"])).strip().lower()
                    if "lab" in val or "sessional" in val:
                        c_type = "Lab"
                elif "lab" in title.lower() or "sessional" in title.lower() or credits <= 1.5:
                    c_type = "Lab"

                # Upsert faculty profile (preserves existing designation/PhD/custom load settings)
                conn.execute("""
                    INSERT INTO faculty_profiles (initial, full_name)
                    VALUES (?, ?)
                    ON CONFLICT(initial) DO UPDATE SET
                        full_name = CASE WHEN excluded.full_name != excluded.initial THEN excluded.full_name ELSE faculty_profiles.full_name END
                """, (raw_init, raw_name))

                conn.execute("""
                    INSERT INTO assignments
                    (semester_id, faculty_initial, department, course_code, course_title, section, course_type, credits, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Active')
                """, (semester_id, raw_init, dept_clean, code, title, section, c_type, credits))
                inserted_count += 1

        return inserted_count