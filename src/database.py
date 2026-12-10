from contextlib import contextmanager
import sqlite3
from pathlib import Path
from typing import Optional

DEFAULT_DB_DIR = Path.home() / "UIU_Overload_Data"


class DatabaseManager:
    def __init__(self, db_path: Optional[str] = None):
        if db_path:
            self.db_path = Path(db_path)
        else:
            DEFAULT_DB_DIR.mkdir(parents=True, exist_ok=True)
            self.db_path = DEFAULT_DB_DIR / "uiu_overload.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def init_db(self):
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS semesters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    class_start_date TEXT DEFAULT 'Oct. 27, 2026',
                    memo_date TEXT DEFAULT 'November 22, 2026',
                    memo_ref TEXT DEFAULT 'UIU/CSE/Extra Load/2026-11/165',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS faculty_profiles (
                    initial TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    designation TEXT DEFAULT '',
                    employment_type TEXT DEFAULT 'Full-Time',
                    has_phd INTEGER DEFAULT 0,
                    custom_normal_theory REAL DEFAULT NULL,
                    custom_normal_lab REAL DEFAULT NULL,
                    custom_note TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS rate_table (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    academic_level TEXT NOT NULL,
                    employment_type TEXT NOT NULL,
                    designation TEXT NOT NULL,
                    has_phd INTEGER NOT NULL,
                    min_rate REAL NOT NULL,
                    max_rate REAL NOT NULL,
                    UNIQUE(academic_level, employment_type, designation, has_phd)
                );

                CREATE TABLE IF NOT EXISTS assignments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    semester_id INTEGER NOT NULL,
                    faculty_initial TEXT NOT NULL,
                    department TEXT NOT NULL,
                    course_code TEXT NOT NULL,
                    course_title TEXT DEFAULT '',
                    section TEXT NOT NULL,
                    course_type TEXT NOT NULL,
                    credits REAL DEFAULT 3.0,
                    reg_count INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'Active',
                    FOREIGN KEY (semester_id) REFERENCES semesters(id) ON DELETE CASCADE,
                    FOREIGN KEY (faculty_initial) REFERENCES faculty_profiles(initial)
                );

                CREATE TABLE IF NOT EXISTS semester_financials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    semester_id INTEGER NOT NULL,
                    faculty_initial TEXT NOT NULL,
                    selected_ug_pt_rate REAL DEFAULT NULL,
                    selected_grad_pt_rate REAL DEFAULT NULL,
                    manual_override_amount REAL DEFAULT NULL,
                    override_reason TEXT DEFAULT '',
                    is_deleted_from_summary INTEGER DEFAULT 0,
                    UNIQUE(semester_id, faculty_initial),
                    FOREIGN KEY (semester_id) REFERENCES semesters(id) ON DELETE CASCADE,
                    FOREIGN KEY (faculty_initial) REFERENCES faculty_profiles(initial)
                );
            """)
            self._seed_defaults(conn)

    def _seed_defaults(self, conn: sqlite3.Connection):
        default_settings = {
            "institution": "United International University",
            "department_office": "Office of the Head, CSE Dept.",
            "lab_overload_multiplier": "0.5",
            "grad_lecturer_rate": "0.0",
            "admin_name": "Golam Mostofa Mahin",
            "admin_designation": "Assistant Executive, Program Office, CSE",
            "sig_prepared_name": "Golam Mostofa Mahin",
            "sig_prepared_title": "Assistant Executive, Program Office, CSE",
            "sig_checked_name": "Mir Mohammad Monir",
            "sig_checked_title": "Joint Registrar, CSE",
            "sig_rec1_name": "Dr. Suman Ahmmed",
            "sig_rec1_title": "Head, Dept. of CSE",
            "sig_rec2_name": "Dr. Hasan Sarwar",
            "sig_rec2_title": "Dean, SoSE",
            "sig_reg_name": "Dr. Md. Zulfiqur Rahman",
            "sig_reg_title": "Registrar",
            "sig_app_name": "Dr. Md. Abul Kashem Mia",
            "sig_app_title": "Vice Chancellor",
        }
        for k, v in default_settings.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

        rates = [
            # UG Full-Time
            ("UG", "Full-Time", "Lecturer", 0, 57750, 57750),
            ("UG", "Full-Time", "Lecturer", 1, 57750, 57750),
            ("UG", "Full-Time", "Assistant Professor", 0, 74250, 74250),
            ("UG", "Full-Time", "Assistant Professor", 1, 82500, 82500),
            ("UG", "Full-Time", "Associate Professor", 0, 99000, 99000),
            ("UG", "Full-Time", "Associate Professor", 1, 99000, 99000),
            ("UG", "Full-Time", "Professor", 0, 123750, 123750),
            ("UG", "Full-Time", "Professor", 1, 123750, 123750),
            # UG Part-Time
            ("UG", "Part-Time", "Lecturer", 0, 57750, 66000),
            ("UG", "Part-Time", "Lecturer", 1, 57750, 66000),
            ("UG", "Part-Time", "Assistant Professor", 0, 74250, 82500),
            ("UG", "Part-Time", "Assistant Professor", 1, 92400, 105000),
            ("UG", "Part-Time", "Associate Professor", 0, 99000, 115500),
            ("UG", "Part-Time", "Associate Professor", 1, 99000, 115500),
            ("UG", "Part-Time", "Professor", 0, 123750, 132000),
            ("UG", "Part-Time", "Professor", 1, 123750, 132000),
            # GRAD Full-Time
            ("GRAD", "Full-Time", "Assistant Professor", 0, 82500, 82500),
            ("GRAD", "Full-Time", "Assistant Professor", 1, 90750, 90750),
            ("GRAD", "Full-Time", "Associate Professor", 0, 107250, 107250),
            ("GRAD", "Full-Time", "Associate Professor", 1, 107250, 107250),
            ("GRAD", "Full-Time", "Professor", 0, 128700, 128700),
            ("GRAD", "Full-Time", "Professor", 1, 128700, 128700),
            # GRAD Part-Time
            ("GRAD", "Part-Time", "Assistant Professor", 0, 85800, 99000),
            ("GRAD", "Part-Time", "Assistant Professor", 1, 99000, 115500),
            ("GRAD", "Part-Time", "Associate Professor", 0, 107250, 130900),
            ("GRAD", "Part-Time", "Associate Professor", 1, 107250, 130900),
            ("GRAD", "Part-Time", "Professor", 0, 128700, 154000),
            ("GRAD", "Part-Time", "Professor", 1, 128700, 154000),
        ]
        conn.executemany("""
            INSERT OR IGNORE INTO rate_table
            (academic_level, employment_type, designation, has_phd, min_rate, max_rate)
            VALUES (?, ?, ?, ?, ?, ?)
        """, rates)

    def get_setting(self, key: str, default: str = "") -> str:
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        with self.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))

    def get_or_create_semester(self, name: str) -> int:
        with self.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO semesters (name) VALUES (?)", (name.strip(),))
            row = conn.execute("SELECT id FROM semesters WHERE name = ?", (name.strip(),)).fetchone()
            return row["id"]

    def list_semesters(self):
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM semesters ORDER BY id DESC").fetchall()]