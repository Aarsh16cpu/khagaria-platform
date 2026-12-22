"""Service functions for organization hierarchy, scoping, and eligibility.

Other modules call these functions instead of querying org_hierarchy tables directly.
"""

from __future__ import annotations

from collections import deque

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ROLE_AUTHORITY, ROLE_COORDINATOR, ROLE_DEPT_HEAD, CurrentUser
from app.modules.org_hierarchy.models import Department, Office, Officer


def list_departments(db: Session) -> list[Department]:
    """Return all departments ordered by name."""
    return list(db.scalars(select(Department).order_by(Department.name)).all())


def get_department(db: Session, department_id: int) -> Department | None:
    """Return a department by ID."""
    return db.get(Department, department_id)


def list_offices(db: Session) -> list[Office]:
    """Return all offices ordered by level and name."""
    return list(db.scalars(select(Office).order_by(Office.level, Office.name)).all())


def get_office(db: Session, office_id: int) -> Office | None:
    """Return an office by ID."""
    return db.get(Office, office_id)


def get_officer(db: Session, officer_id: int) -> Officer | None:
    """Return an officer by ID."""
    return db.get(Officer, officer_id)


def _office_and_dept_maps(db: Session) -> tuple[dict[int, Office], dict[int, Department]]:
    offices = {o.id: o for o in db.scalars(select(Office)).all()}
    departments = {d.id: d for d in db.scalars(select(Department)).all()}
    return offices, departments


def build_current_user(db: Session, officer_id: int) -> CurrentUser | None:
    """Resolve an active officer into the auth CurrentUser representation."""
    officer = db.get(Officer, officer_id)
    if officer is None or not officer.is_active:
        return None
    office = db.get(Office, officer.office_id)
    if office is None:
        return None
    department = db.get(Department, office.department_id) if office.department_id else None
    return CurrentUser(
        id=officer.id,
        name=officer.name,
        designation=officer.designation,
        office_id=office.id,
        department_id=office.department_id,
        role=officer.role,
        office_name=office.name,
        department_name=department.name if department else None,
    )


def get_descendant_office_ids(db: Session, root_office_id: int) -> set[int]:
    """Return root_office_id plus all child/descendant office IDs (portable BFS)."""
    offices = list(db.scalars(select(Office)).all())
    children_by_parent: dict[int | None, list[int]] = {}
    for office in offices:
        children_by_parent.setdefault(office.parent_id, []).append(office.id)

    visited: set[int] = set()
    queue: deque[int] = deque([root_office_id])
    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        for child_id in children_by_parent.get(current, ()):
            if child_id not in visited:
                queue.append(child_id)
    return visited


def get_supervisor_office_id(db: Session, office_id: int) -> int | None:
    """Return the immediate parent office ID for escalation."""
    office = db.get(Office, office_id)
    if office is None:
        return None
    return office.parent_id


def get_dept_head_office_id(db: Session, department_id: int) -> int | None:
    """Return the district-level office ID for the department head, if present."""
    stmt = (
        select(Office.id)
        .join(Officer, Officer.office_id == Office.id)
        .where(
            Office.department_id == department_id,
            Officer.role == ROLE_DEPT_HEAD,
            Officer.is_active.is_(True),
        )
        .limit(1)
    )
    office_id = db.scalar(stmt)
    if office_id is not None:
        return office_id
    fallback = select(Office.id).where(Office.department_id == department_id).order_by(Office.id).limit(1)
    return db.scalar(fallback)


def get_authority_office_id(db: Session) -> int | None:
    """Return the District Magistrate (authority) office ID."""
    stmt = (
        select(Office.id)
        .join(Officer, Officer.office_id == Office.id)
        .where(Officer.role == ROLE_AUTHORITY, Officer.is_active.is_(True))
        .limit(1)
    )
    return db.scalar(stmt)


def serialize_officers(db: Session, officers: list[Officer]) -> list[dict[str, object]]:
    """Enrich Officer rows with office and department names."""
    offices, departments = _office_and_dept_maps(db)
    results: list[dict[str, object]] = []
    for officer in officers:
        office = offices.get(officer.office_id)
        dept = departments.get(office.department_id) if office and office.department_id else None
        results.append(
            {
                "id": officer.id,
                "name": officer.name,
                "designation": officer.designation,
                "office_id": officer.office_id,
                "office_name": office.name if office else "",
                "department_id": office.department_id if office else None,
                "department_name": dept.name if dept else None,
                "role": officer.role,
                "is_active": officer.is_active,
                "on_leave": officer.on_leave,
            }
        )
    return results


def list_demo_officers(db: Session) -> list[dict[str, object]]:
    """List active officers for the prototype role-switcher dropdown."""
    officers = list(
        db.scalars(
            select(Officer)
            .where(Officer.is_active.is_(True))
            .order_by(Officer.role, Officer.name)
        ).all()
    )
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "designation": item["designation"],
            "role": item["role"],
            "office_name": item["office_name"],
            "department_name": item["department_name"],
        }
        for item in serialize_officers(db, officers)
    ]


def list_visible_officers(db: Session, user: CurrentUser) -> list[dict[str, object]]:
    """Return officers visible to the caller based on backend-enforced role scope."""
    if user.role in (ROLE_AUTHORITY, ROLE_COORDINATOR):
        officers = list(db.scalars(select(Officer).order_by(Officer.role, Officer.name)).all())
    elif user.role == ROLE_DEPT_HEAD:
        office_ids = get_descendant_office_ids(db, user.office_id)
        stmt = (
            select(Officer)
            .join(Office, Officer.office_id == Office.id)
            .where((Office.id.in_(office_ids)) | (Office.department_id == user.department_id))
            .order_by(Officer.role, Officer.name)
        )
        officers = list(db.scalars(stmt).all())
    else:
        officer = db.get(Officer, user.id)
        officers = [officer] if officer else []
    return serialize_officers(db, officers)


def list_eligible_officers(db: Session, department_id: int, block: str) -> list[dict[str, object]]:
    """List active, non-leave officers in the department covering the work's block."""
    stmt = (
        select(Officer)
        .join(Office, Officer.office_id == Office.id)
        .where(
            Office.department_id == department_id,
            Officer.is_active.is_(True),
            Officer.on_leave.is_(False),
        )
        .order_by(Officer.id)
    )
    offices, departments = _office_and_dept_maps(db)
    normalized_block = block.strip().lower()
    eligible: list[Officer] = []
    for officer in db.scalars(stmt).all():
        office = offices.get(officer.office_id)
        if office is None:
            continue
        if office.block is None or office.block.strip().lower() == normalized_block:
            eligible.append(officer)

    results: list[dict[str, object]] = []
    for officer in eligible:
        office = offices[officer.office_id]
        dept = departments.get(office.department_id) if office.department_id else None
        results.append(
            {
                "id": officer.id,
                "name": officer.name,
                "designation": officer.designation,
                "office_id": office.id,
                "office_name": office.name,
                "department_id": office.department_id,
                "department_name": dept.name if dept else None,
                "role": officer.role,
                "is_active": officer.is_active,
                "on_leave": officer.on_leave,
            }
        )
    return results
