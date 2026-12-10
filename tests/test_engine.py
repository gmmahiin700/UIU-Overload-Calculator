import tempfile
from src.database import DatabaseManager
from src.calculation_engine import OverloadCalculationEngine


def test_ug_and_grad_priority_rules():
    with tempfile.TemporaryDirectory() as tmp:
        db = DatabaseManager(f"{tmp}/test.db")
        engine = OverloadCalculationEngine(db)
        sem_id = db.get_or_create_semester("Fall 2026")

        with db.connect() as conn:
            conn.execute("""
                INSERT INTO faculty_profiles (initial, full_name, designation, employment_type, has_phd)
                VALUES ('ABC', 'Dr. Test Faculty', 'Assistant Professor', 'Full-Time', 1)
            """)
            sections = [
                (sem_id, "ABC", "BSCSE", "CSE 1111", "A", "Theory", 3.0, 40),
                (sem_id, "ABC", "BSCSE", "CSE 2215", "B", "Theory", 3.0, 38),
                (sem_id, "ABC", "BSDS", "DS 1101", "A", "Theory", 3.0, 35),
                (sem_id, "ABC", "MSCSE", "CSE 6101", "A", "Theory", 3.0, 25),
            ]
            conn.executemany("""
                INSERT INTO assignments (semester_id, faculty_initial, department, course_code, section, course_type, credits, reg_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, sections)

        res = engine.calculate_faculty(sem_id, "ABC")
        assert len(res.normal_sections) == 3
        assert len(res.ug_overload_sections) == 0
        assert len(res.grad_overload_sections) == 1
        assert res.grad_overload_pay == 90750.0
        assert res.final_approved_pay == 90750.0