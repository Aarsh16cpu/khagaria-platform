"""Idempotent seed script for Khagaria District Work Orchestration Platform.

All names and records are strictly fictional. Safe to run repeatedly.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import SessionLocal
from app.modules.org_hierarchy.models import Department, Office, Officer
from app.modules.public_portal.service import publish_work_snapshot
from app.modules.routing_engine.models import TaskTemplate, TemplateTask
from app.modules.tracking_sla.models import FileReference
from app.modules.work_graph.models import Task, TaskDependency, Work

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
    ("Sunita Rao", "District Coordinator", "District Magistrate Office, Khagaria", "coordinator", True, False),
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


def seed_works(db: Session) -> dict[str, int]:
    """Idempotently seed fictional sample works across states and historical tasks."""
    depts = {d.code: d for d in db.scalars(select(Department)).all()}
    officers = {o.name: o for o in db.scalars(select(Officer)).all()}
    dm = officers["Raghavendra Prasad"]
    today = clock.today()

    def _ensure_work(
        code: str,
        title: str,
        category: str,
        block: str,
        priority: int,
        target_offset_days: int,
        state: str,
        lat: float,
        lon: float,
    ) -> Work:
        existing = db.scalar(select(Work).where(Work.code == code))
        if existing is not None:
            return existing
        work = Work(
            code=code,
            title=title,
            category=category,
            block=block,
            priority=priority,
            target_date=today + timedelta(days=target_offset_days),
            state=state,
            latitude=lat,
            longitude=lon,
            created_by=dm.id,
            created_at=clock.now(),
        )
        db.add(work)
        db.flush()
        return work

    def _ensure_task(
        work: Work,
        title: str,
        dept_code: str,
        owner_name: str | None,
        planned_days: int,
        start_offset: int,
        deadline_offset: int,
        status: str,
        sort_order: int,
        public_summary: str,
        blocker_reason: str | None = None,
        completed_offset: int | None = None,
        depends_on: list[Task] | None = None,
    ) -> Task:
        existing = db.scalar(
            select(Task).where(Task.work_id == work.id, Task.title == title)
        )
        if existing is not None:
            return existing
        completed_at = None
        if status == "done" and completed_offset is not None:
            d = today + timedelta(days=completed_offset)
            completed_at = datetime(d.year, d.month, d.day, 10, 0, tzinfo=timezone.utc)
        task = Task(
            work_id=work.id,
            department_id=depts[dept_code].id,
            owner_id=officers[owner_name].id if owner_name else None,
            title=title,
            planned_days=planned_days,
            start_date=today + timedelta(days=start_offset),
            deadline=today + timedelta(days=deadline_offset),
            status=status,
            blocker_reason=blocker_reason,
            public_summary=public_summary,
            completed_at=completed_at,
            sort_order=sort_order,
        )
        db.add(task)
        db.flush()
        for pred in depends_on or []:
            db.add(TaskDependency(task_id=task.id, depends_on_task_id=pred.id))
        db.flush()
        return task

    # Work 1: Drainage clearance in Alauli (in_progress)
    # Active deadlines are placed well past today (45–55d) so advancing the demo clock
    # to Beldaur sanction_deadline + 3 (~28–35d out) keeps Beldaur ranked #1 on Review Hub.
    w1 = _ensure_work(
        "KHG-2026-0001",
        "Drainage clearance, Market Lane, Alauli",
        "drainage_clearance",
        "Alauli",
        1,
        55,
        "in_progress",
        25.6312,
        86.5784,
    )
    t1a = _ensure_task(
        w1, "Site Inspection", "BDO", "Prakash Narayan", 2, -6, -4, "done", 0,
        "Initial inspection of blocked market lane drain completed.",
        completed_offset=-4,
    )
    t1b = _ensure_task(
        w1, "Desilting and Clearance", "MPB", "Deepak Yadav", 5, 0, 45, "in_progress", 1,
        "Desilting work underway along Market Lane stretch.",
        depends_on=[t1a],
    )
    _ensure_task(
        w1, "Quality Verification", "BDO", "Prakash Narayan", 2, 46, 52, "not_started", 2,
        "Post-clearance flow verification pending.",
        depends_on=[t1b],
    )

    # Work 2: Flood relief request in Chautham (approved)
    w2 = _ensure_work(
        "KHG-2026-0002",
        "Flood relief request, Chautham",
        "flood_relief_request",
        "Chautham",
        1,
        60,
        "approved",
        25.5651,
        86.6092,
    )
    t2a = _ensure_task(
        w2, "Damage Assessment", "BDO", "Prakash Narayan", 2, 0, 46, "not_started", 0,
        "Rapid field assessment of affected habitations scheduled.",
    )
    _ensure_task(
        w2, "Emergency Water Provision", "PHED", "Smita Sinha", 3, 47, 52, "not_started", 1,
        "Temporary safe drinking water supply planned.",
        depends_on=[t2a],
    )
    _ensure_task(
        w2, "Temporary Shelter Setup", "BCD", "Pooja Kumari", 4, 47, 56, "not_started", 2,
        "Community shelter preparation planned.",
        depends_on=[t2a],
    )

    # Work 3: Completed historical school repair in Alauli (keeps Beldaur clean for live demo!)
    w3 = _ensure_work(
        "KHG-2026-0003",
        "Repair Primary School Annex, Alauli",
        "school_repair",
        "Alauli",
        2,
        -5,
        "completed",
        25.6350,
        86.5820,
    )
    t3a = _ensure_task(
        w3, "Administrative Sanction", "DEO", "Neha Kumari", 4, -20, -16, "done", 0,
        "Administrative sanction issued.",
        completed_offset=-17,
    )
    _ensure_task(
        w3, "Building Repair", "BCD", "Rohan Mandal", 8, -15, -7, "done", 1,
        "Roof waterproofing and classroom masonry completed.",
        completed_offset=-8,
        depends_on=[t3a],
    )
    _ensure_task(
        w3, "Water Supply", "PHED", "Smita Sinha", 6, -15, -9, "done", 2,
        "Handpump and storage tank restored.",
        completed_offset=-6,  # slightly late to differentiate on-time rate later
    )

    # Extra historical task for Amitabh Roy (BCD) to create realistic routing signal variety.
    w4 = _ensure_work(
        "KHG-2026-0004",
        "Structural Audit & Repair, Block School, Chautham",
        "school_repair",
        "Chautham",
        3,
        -2,
        "completed",
        25.5700,
        86.6120,
    )
    _ensure_task(
        w4, "Building Repair", "BCD", "Amitabh Roy", 5, -14, -9, "done", 0,
        "Boundary wall and classroom plastering completed.",
        completed_offset=-10,
    )
    _ensure_task(
        w4, "Follow-up Drainage Repair", "BCD", "Rohan Mandal", 4, -10, -6, "done", 1,
        "School courtyard drainage channel completed.",
        completed_offset=-3,  # late completion
    )

    db.flush()
    return {
        "works": db.query(Work).count(),
        "tasks": db.query(Task).count(),
        "dependencies": db.query(TaskDependency).count(),
    }


TEMPLATES = [
    {
        "category": "school_repair",
        "name": "School Repair Standard Workflow",
        "description": "Administrative sanction precedes building repair; water supply runs in parallel.",
        "tasks": [
            ("Administrative Sanction", "DEO", 5, 0, None, "Departmental approval for repair work."),
            ("Building Repair", "BCD", 10, 1, "Administrative Sanction", "Structural and classroom repair works."),
            ("Water Supply", "PHED", 7, 2, None, "Drinking water supply restoration."),
        ],
    },
    {
        "category": "drainage_clearance",
        "name": "Drainage Clearance Workflow",
        "description": "Inspection followed by desilting and final flow verification.",
        "tasks": [
            ("Site Inspection", "BDO", 2, 0, None, "Initial site inspection of drainage line."),
            ("Desilting and Clearance", "MPB", 5, 1, "Site Inspection", "Desilting and obstruction removal."),
            ("Quality Verification", "BDO", 2, 2, "Desilting and Clearance", "Post-clearance flow check."),
        ],
    },
    {
        "category": "flood_relief_request",
        "name": "Flood Relief Response Workflow",
        "description": "Rapid assessment followed by parallel water supply and shelter setup.",
        "tasks": [
            ("Damage Assessment", "BDO", 2, 0, None, "Assessment of flood-affected area."),
            ("Emergency Water Provision", "PHED", 3, 1, "Damage Assessment", "Emergency drinking water supply."),
            ("Temporary Shelter Setup", "BCD", 4, 2, "Damage Assessment", "Temporary shelter readiness."),
        ],
    },
]


def seed_templates(db: Session) -> dict[str, int]:
    """Idempotently seed routing task templates."""
    depts = {d.code: d for d in db.scalars(select(Department)).all()}
    for spec in TEMPLATES:
        tmpl = db.scalar(select(TaskTemplate).where(TaskTemplate.category == spec["category"]))
        if tmpl is None:
            tmpl = TaskTemplate(
                category=spec["category"],
                name=spec["name"],
                description=spec["description"],
            )
            db.add(tmpl)
            db.flush()

        task_by_title: dict[str, TemplateTask] = {
            t.title: t
            for t in db.scalars(
                select(TemplateTask).where(TemplateTask.template_id == tmpl.id)
            ).all()
        }
        for title, dept_code, days, order, dep_title, pub_summary in spec["tasks"]:
            if title in task_by_title:
                continue
            dep_id = task_by_title[dep_title].id if dep_title and dep_title in task_by_title else None
            tt = TemplateTask(
                template_id=tmpl.id,
                title=title,
                department_id=depts[dept_code].id,
                default_days=days,
                sort_order=order,
                depends_on_template_task_id=dep_id,
                default_public_summary=pub_summary,
            )
            db.add(tt)
            db.flush()
            task_by_title[title] = tt

    return {
        "templates": db.query(TaskTemplate).count(),
        "template_tasks": db.query(TemplateTask).count(),
    }


def seed_file_references(db: Session) -> dict[str, int]:
    """Idempotently seed a resolved e-Office file reference on KHG-2026-0001.

    Marked resolved so fresh DB starts with 0 open flags and the Beldaur sanction
    ranks #1 on the review list after the demo clock advances.
    """
    work = db.scalar(select(Work).where(Work.code == "KHG-2026-0001"))
    if work is not None:
        task = db.scalar(
            select(Task).where(Task.work_id == work.id, Task.title == "Desilting and Clearance")
        )
        existing = db.scalar(
            select(FileReference).where(FileReference.efile_number == "E-KHG/DRN/2026/041")
        )
        if existing is None:
            db.add(
                FileReference(
                    work_id=work.id,
                    task_id=task.id if task else None,
                    efile_number="E-KHG/DRN/2026/041",
                    pending_since=clock.today() - timedelta(days=5),
                    decision_required="Approve supplementary desilting disposal estimate",
                    resolved_at=clock.now(),
                )
            )
            db.flush()
    return {"file_references": db.query(FileReference).count()}


def seed_public_snapshots(db: Session) -> dict[str, int]:
    """Idempotently publish initial public snapshots for sample works (no officer names)."""
    dm = db.scalar(select(Officer).where(Officer.role == "authority"))
    if dm is None:
        return {"public_snapshots": 0}
    count = 0
    for code in ("KHG-2026-0001", "KHG-2026-0002", "KHG-2026-0003"):
        work = db.scalar(select(Work).where(Work.code == code))
        if work is not None:
            publish_work_snapshot(
                db,
                work_id=work.id,
                actor_id=dm.id,
                show_officer_names=False,
            )
            count += 1
    return {"public_snapshots": count}


def seed_all(db: Session) -> dict[str, int]:
    """Run all phase seeds idempotently."""
    counts = seed_org(db)
    counts.update(seed_works(db))
    counts.update(seed_templates(db))
    counts.update(seed_file_references(db))
    counts.update(seed_public_snapshots(db))
    db.commit()
    return counts


def main() -> None:
    with SessionLocal() as db:
        counts = seed_all(db)
    print(f"Seed complete: {counts}")


if __name__ == "__main__":
    main()
