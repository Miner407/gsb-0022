import csv
from datetime import datetime
from typing import Optional, List, Dict, Any
from db import get_connection


VALID_STATUSES = {"pending", "in_progress", "completed"}
VALID_PAYMENT_STATUSES = {"unpaid", "partial", "paid"}


def _row_to_dict(row) -> Dict[str, Any]:
    d = dict(row)
    d["over_budget"] = d["budget"] > 0 and d["actual_cost"] > d["budget"]
    d["remaining_budget"] = d["budget"] - d["actual_cost"]
    return d


def create_project(
    name: str,
    room: str,
    budget: float = 0,
    supplier_quote: Optional[float] = None,
    actual_cost: float = 0,
    status: str = "pending",
    payment_status: str = "unpaid",
    notes: Optional[str] = None,
) -> int:
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status. Must be one of {VALID_STATUSES}")
    if payment_status not in VALID_PAYMENT_STATUSES:
        raise ValueError(f"Invalid payment_status. Must be one of {VALID_PAYMENT_STATUSES}")
    if budget < 0:
        raise ValueError("Budget cannot be negative")
    if actual_cost < 0:
        raise ValueError("Actual cost cannot be negative")

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO repair_projects
                (name, room, budget, supplier_quote, actual_cost, status, payment_status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, room, budget, supplier_quote, actual_cost, status, payment_status, notes),
        )
        return cursor.lastrowid


def get_project(project_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM repair_projects WHERE id = ?",
            (project_id,),
        ).fetchone()
        return _row_to_dict(row) if row else None


def list_projects(
    room: Optional[str] = None,
    status: Optional[str] = None,
    over_budget: Optional[bool] = None,
    payment_status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = "SELECT * FROM repair_projects WHERE 1=1"
    params = []

    if room:
        query += " AND room = ?"
        params.append(room)
    if status:
        query += " AND status = ?"
        params.append(status)
    if payment_status:
        query += " AND payment_status = ?"
        params.append(payment_status)

    query += " ORDER BY updated_at DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        projects = [_row_to_dict(r) for r in rows]

    if over_budget is not None:
        projects = [p for p in projects if p["over_budget"] == over_budget]

    return projects


def update_project(project_id: int, **fields) -> bool:
    allowed_fields = {
        "name", "room", "budget", "supplier_quote", "actual_cost",
        "status", "payment_status", "notes",
    }
    update_fields = {k: v for k, v in fields.items() if k in allowed_fields and v is not None}

    if "status" in update_fields and update_fields["status"] not in VALID_STATUSES:
        raise ValueError(f"Invalid status. Must be one of {VALID_STATUSES}")
    if "payment_status" in update_fields and update_fields["payment_status"] not in VALID_PAYMENT_STATUSES:
        raise ValueError(f"Invalid payment_status. Must be one of {VALID_PAYMENT_STATUSES}")
    if "budget" in update_fields and update_fields["budget"] < 0:
        raise ValueError("Budget cannot be negative")
    if "actual_cost" in update_fields and update_fields["actual_cost"] < 0:
        raise ValueError("Actual cost cannot be negative")

    if not update_fields:
        return False

    update_fields["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join(f"{k} = ?" for k in update_fields.keys())
    values = list(update_fields.values())
    values.append(project_id)

    with get_connection() as conn:
        cursor = conn.execute(
            f"UPDATE repair_projects SET {set_clause} WHERE id = ?",
            values,
        )
        return cursor.rowcount > 0


def delete_project(project_id: int) -> bool:
    with get_connection() as conn:
        conn.execute("DELETE FROM payments WHERE project_id = ?", (project_id,))
        cursor = conn.execute("DELETE FROM repair_projects WHERE id = ?", (project_id,))
        return cursor.rowcount > 0


def add_payment(project_id: int, amount: float, notes: Optional[str] = None) -> int:
    if amount <= 0:
        raise ValueError("Payment amount must be positive")
    project = get_project(project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found")

    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO payments (project_id, amount, notes) VALUES (?, ?, ?)",
            (project_id, amount, notes),
        )
        new_actual = project["actual_cost"] + amount
        new_payment_status = "paid" if new_actual >= project["budget"] > 0 else "partial"
        if project["budget"] == 0:
            new_payment_status = "partial" if new_actual > 0 else "unpaid"

        conn.execute(
            "UPDATE repair_projects SET actual_cost = ?, payment_status = ?, updated_at = datetime('now','localtime') WHERE id = ?",
            (new_actual, new_payment_status, project_id),
        )
        return cursor.lastrowid


def get_payments(project_id: int) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM payments WHERE project_id = ? ORDER BY payment_date DESC",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def monthly_summary(year: Optional[int] = None) -> List[Dict[str, Any]]:
    if year is None:
        year = datetime.now().year

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                CAST(strftime('%m', created_at) AS INTEGER) AS month,
                COUNT(*) AS project_count,
                SUM(budget) AS total_budget,
                SUM(actual_cost) AS total_actual,
                SUM(CASE WHEN actual_cost > budget AND budget > 0 THEN 1 ELSE 0 END) AS over_budget_count
            FROM repair_projects
            WHERE CAST(strftime('%Y', created_at) AS INTEGER) = ?
            GROUP BY month
            ORDER BY month
            """,
            (year,),
        ).fetchall()
        return [dict(r) for r in rows]


def over_budget_report() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM repair_projects
            WHERE budget > 0 AND actual_cost > budget
            ORDER BY (actual_cost - budget) DESC
            """
        ).fetchall()
        return [_row_to_dict(r) for r in rows]


def export_csv(file_path: str, projects: Optional[List[Dict[str, Any]]] = None) -> int:
    if projects is None:
        projects = list_projects()

    fieldnames = [
        "id", "name", "room", "budget", "supplier_quote", "actual_cost",
        "remaining_budget", "over_budget", "status", "payment_status",
        "notes", "created_at", "updated_at",
    ]

    with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for p in projects:
            writer.writerow(p)

    return len(projects)


def list_rooms() -> List[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT room FROM repair_projects ORDER BY room"
        ).fetchall()
        return [r["room"] for r in rows]


def recalculate_project(project_id: int) -> Dict[str, Any]:
    """根据付款明细重新计算单个项目的 actual_cost 和 payment_status。

    返回:
        {
            "project_id": int,
            "project_name": str,
            "before": {"actual_cost": float, "payment_status": str},
            "after": {"actual_cost": float, "payment_status": str},
            "diff": float,
            "payments_total": float,
            "payment_count": int,
        }
    """
    project = get_project(project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found")

    payments = get_payments(project_id)
    payments_total = sum(p["amount"] for p in payments)
    payment_count = len(payments)

    before_actual = project["actual_cost"]
    before_payment = project["payment_status"]

    if payments_total >= project["budget"] > 0:
        new_payment_status = "paid"
    elif payments_total > 0:
        new_payment_status = "partial"
    else:
        new_payment_status = "unpaid"

    update_project(
        project_id,
        actual_cost=payments_total,
        payment_status=new_payment_status,
    )

    return {
        "project_id": project_id,
        "project_name": project["name"],
        "before": {
            "actual_cost": before_actual,
            "payment_status": before_payment,
        },
        "after": {
            "actual_cost": payments_total,
            "payment_status": new_payment_status,
        },
        "diff": payments_total - before_actual,
        "payments_total": payments_total,
        "payment_count": payment_count,
    }


def recalculate_all() -> List[Dict[str, Any]]:
    """重算所有项目的实际支出和付款状态，返回所有项目的差异列表。"""
    projects = list_projects()
    results = []
    for p in projects:
        results.append(recalculate_project(p["id"]))
    return results
