"""Idempotent seed script for Khagaria District Work Orchestration Platform.

All names and records are strictly fictional. Safe to run repeatedly.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.modules.org_hierarchy.models import Department, Office, Officer

DEPARTMENTS = [
    ("BCD", "Building Construction"),
    ("PHED", "Public Health Engineering"),
    ("DEO", "District Education Office"),
    ("BDO", "Block Development Office"),
    ("MPB", "Municipal or Panchayat Body"),
]

# (name, level, parent_name, dept_code, block)
OFFICES = [
    ("District Magistrate Office, Khagaria", "district", None, None, None),
    ("District Education Office, Khagaria", "district", "District Magistrate Office, Khagaria", "DEO", None),
    ("Building Construction Division, Khagaria", "district", "District Magistrate Office, Khagaria", "BCD", None),
    ("Public Health Engineering Division, Khagaria", "district", "District Magistrate Office, Khagaria", "PHED", None),
    ("District Panchayat & Municipal Cell, Khagaria", "district", "District Magistrate Office, Khagaria", "MPB", None),
    ("Block Development Office, Beldaur", "block", "District Magistrate Office, Khagaria", "BDO", "Beldaur"),
    ("Block Development Office, Alauli", "block", "District Magistrate Office, Khagaria", "BDO", "Alauli"),
    ("Block Development Office, Chautham", "block", "District Magistrate Office, Khagaria", "BDO", "Chautham"),
    ("DEO Circle Office, Beldaur", "circle", "District Education Office, Khagaria", "DEO", "Beldaur"),
    ("BCD Field Unit, Beldaur", "field", "Building Construction Division, Khagaria", "BCD", "Beldaur"),
    ("BCD Field Unit, Alauli", "field", "Building Construction Division, Khagaria", "BCD", "Alauli"),
    ("BCD Field Unit, Chautham", "field", "Building Construction Division, Khagaria", "BCD", "Chautham"),
    ("PHED Circle Office, Beldaur", "circle", "Public Health Engineering Division, Khagaria", "PHED", "Beldaur"),
    ("PHED Field Unit, Chautham", "field", "Public Health Engineering Division, Khagaria", "PHED", "Chautham"),
    ("Market Sanitation Cell, Alauli", "field", "District Panchayat & Municipal Cell, Khagaria", "MPB", "Alauli"),
]

# (name, designation, office_name, role, is_active, on_leave) — all fictional
OFFICERS = [
    ("Raghavendra Prasad", "District Magistrate (Demo)", "District Magistrate Office, Khagaria", "authority", True, False),
    ("Ananya Verma", "District Coordinator", "District Magistrate Office, Khagaria", "coordinator", True, False),
    ("Mahesh Tiwari", "District Education Officer", "District Education Office, Khagaria", "dept_head", True, False),
    ("Suresh Kulkarni", "Executive Engineer (BCD)", "Building Construction Division, Khagaria", "dept_head", True, False),
    ("Kavita Jha", "Executive Engineer (PHED)", "Public Health Engineering Division, Khagaria", "dept_head", True, False),
    ("Devendra Singh", "Municipal & Panchayat Nodal Officer", "District Panchayat & Municipal Cell, Khagaria", "dept_head", True, False),
    ("Prakash Narayan", "Block Development Officer, Beldaur", "Block Development Office, Beldaur", "dept_head", True, False),
    ("Neha Kumari", "Block Education Officer, Beldaur", "DEO Circle Office, Beldaur", "field_staff", True, False),
    ("Rohan Mandal", "Junior Engineer (BCD), Beldaur", "BCD Field Unit, Beldaur", "field_staff", True, False),
    ("Amitabh Roy", "Assistant Engineer (BCD), District Pool", "Building Construction Division, Khagaria", "field_staff", True, False),
    ("Smita Sinha", "Junior Engineer (PHED), Beldaur", "PHED Circle Office, Beldaur", "field_staff", True, False),
    ("Vivek Kumar", "Junior Engineer (PHED), District Pool", "Public Health Engineering Division, Khagaria", "field_staff", True, True),
    ("Deepak Yadav", "Field Inspector, Alauli", "Market Sanitation Cell, Alauli", "field_staff", True, False),
    ("Pooja Kumari", "Field Engineer (BCD), Chautham", "BCD Field Unit, Chautham", "field_staff", True, False),
]


def seed_org(db: Session) -> dict[str, int]:
    """Idempotently seed departments, offices, and fictional officers."""
    dept_by_code: dict[str, Department] = {}
    for code, name in DEPARTMENTS:
        dept = db.scalar(select(Department).where(Department.code == code))
        if dept is None:
            dept = Department(code=code, name=name)
            db.add(dept)
            db.flush()
        dept_by_code[code] = dept

    office_by_name: dict[str, Office] = {}
    for name, level, parent_name, dept_code, block in OFFICES:
        office = db.scalar(select(Office).where(Office.name == name))
        parent_id = office_by_name[parent_name].id if parent_name else None
        department_id = dept_by_code[dept_code].id if dept_code else None
        if office is None:
            office = Office(
                name=name,
                level=level,
                parent_id=parent_id,
                department_id=department_id,
                block=block,
            )
            db.add(office)
            db.flush()
        office_by_name[name] = office

    for name, designation, office_name, role, is_active, on_leave in OFFICERS:
        existing = db.scalar(
            select(Officer).where(
                Officer.name == name,
                Officer.designation == designation,
            )
        )
        if existing is None:
            db.add(
                Officer(
                    name=name,
                    designation=designation,
                    office_id=office_by_name[office_name].id,
                    role=role,
                    is_active=is_active,
                    on_leave=on_leave,
                )
            )
    db.flush()

    return {
        "departments": db.query(Department).count(),
        "offices": db.query(Office).count(),
        "officers": db.query(Officer).count(),
    }


def seed_all(db: Session) -> dict[str, int]:
    """Run all phase seeds idempotently."""
    counts = seed_org(db)
    db.commit()
    return counts


def main() -> None:
    with SessionLocal() as db:
        counts = seed_all(db)
    print(f"Seed complete: {counts}")


if __name__ == "__main__":
    main()
