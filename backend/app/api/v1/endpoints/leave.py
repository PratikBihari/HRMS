from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_scoped_employee_ids, require_permissions
from app.core.database import get_db
from app.models import Employee, Holiday, LeaveApplication, LeaveBalance, LeavePolicy, LeaveType
from app.services.notification_service import send_notification_sync

router = APIRouter(prefix="/leaves", tags=["Leave Management"])


class LeaveTypeCreate(BaseModel):
    name: str
    code: str
    is_paid: bool = True
    annual_quota: float = 12.0
    accrual_frequency: str = "MONTHLY"
    max_carry_forward: float = 0.0
    encashable: bool = False
    requires_document: bool = False
    allow_half_day: bool = True


class LeaveApplyRequest(BaseModel):
    leave_type_id: str
    start_date: date
    end_date: date
    is_half_day: bool = False
    reason: str


class LeaveDecisionRequest(BaseModel):
    decision: str  # APPROVE, REJECT
    comment: Optional[str] = None


def _calculate_leave_days(db: Session, tenant_id: str, start_date: date, end_date: date, is_half_day: bool) -> float:
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="End date cannot precede start date")
    if is_half_day:
        return 0.5
    holiday_dates = {
        h.date for h in db.query(Holiday).filter(Holiday.tenant_id == tenant_id, Holiday.date >= start_date, Holiday.date <= end_date).all()
    }
    days = 0.0
    cur = start_date
    while cur <= end_date:
        if cur.weekday() < 5 and cur not in holiday_dates:
            days += 1.0
        cur += timedelta(days=1)
    return max(days, 1.0) if start_date == end_date else days


@router.get("/types")
def list_leave_types(ctx: CurrentContext = Depends(require_permissions("leave:read")), db: Session = Depends(get_db)):
    types = db.query(LeaveType).filter(LeaveType.tenant_id == ctx.tenant_id).all()
    policies = {p.leave_type_id: p for p in db.query(LeavePolicy).filter(LeavePolicy.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": t.id,
            "name": t.name,
            "code": t.code,
            "is_paid": t.is_paid,
            "annual_quota": float(t.annual_quota),
            "accrual_frequency": t.accrual_frequency,
            "max_carry_forward": float(t.max_carry_forward),
            "encashable": t.encashable,
            "requires_document": t.requires_document,
            "multi_level_approval": policies[t.id].multi_level_approval if t.id in policies else False,
        }
        for t in types
    ]


@router.post("/types", status_code=status.HTTP_201_CREATED)
def create_leave_type(payload: LeaveTypeCreate, ctx: CurrentContext = Depends(require_permissions("leave:manage_policy")), db: Session = Depends(get_db)):
    lt = LeaveType(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(lt)
    db.flush()
    db.add(LeavePolicy(tenant_id=ctx.tenant_id, name=f"{lt.name} Policy", leave_type_id=lt.id))
    db.commit()
    db.refresh(lt)
    return lt


@router.get("/balances")
def list_leave_balances(
    employee_id: Optional[str] = None,
    year: Optional[int] = None,
    ctx: CurrentContext = Depends(require_permissions("leave:read")),
    db: Session = Depends(get_db),
):
    target_year = year or date.today().year
    target_emp_id = employee_id or (ctx.employee.id if ctx.employee else None)
    q = db.query(LeaveBalance).filter(LeaveBalance.tenant_id == ctx.tenant_id, LeaveBalance.year == target_year)
    if target_emp_id:
        q = q.filter(LeaveBalance.employee_id == target_emp_id)
    else:
        scoped_ids = get_scoped_employee_ids(db, ctx)
        if scoped_ids is not None:
            q = q.filter(LeaveBalance.employee_id.in_(scoped_ids))

    lt_map = {lt.id: lt for lt in db.query(LeaveType).filter(LeaveType.tenant_id == ctx.tenant_id).all()}
    rows = q.all()
    return [
        {
            "id": b.id,
            "employee_id": b.employee_id,
            "leave_type_id": b.leave_type_id,
            "leave_type_name": lt_map[b.leave_type_id].name if b.leave_type_id in lt_map else "",
            "leave_type_code": lt_map[b.leave_type_id].code if b.leave_type_id in lt_map else "",
            "year": b.year,
            "allocated": float(b.allocated),
            "accrued": float(b.accrued),
            "carried_forward": float(b.carried_forward),
            "used": float(b.used),
            "pending": float(b.pending),
            "available": round(float(b.allocated) + float(b.carried_forward) - float(b.used) - float(b.pending), 2),
        }
        for b in rows
    ]


@router.get("/applications")
def list_leave_applications(
    status_filter: Optional[str] = None,
    ctx: CurrentContext = Depends(require_permissions("leave:read")),
    db: Session = Depends(get_db),
):
    q = db.query(LeaveApplication).filter(LeaveApplication.tenant_id == ctx.tenant_id)
    scoped_ids = get_scoped_employee_ids(db, ctx)
    if scoped_ids is not None:
        q = q.filter(LeaveApplication.employee_id.in_(scoped_ids))
    if status_filter:
        q = q.filter(LeaveApplication.status == status_filter)

    rows = q.order_by(LeaveApplication.created_at.desc()).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    lt_map = {lt.id: lt.name for lt in db.query(LeaveType).filter(LeaveType.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": emp_map.get(a.employee_id, ""),
            "leave_type_id": a.leave_type_id,
            "leave_type_name": lt_map.get(a.leave_type_id, ""),
            "start_date": a.start_date,
            "end_date": a.end_date,
            "days_count": float(a.days_count),
            "is_half_day": a.is_half_day,
            "reason": a.reason,
            "status": a.status,
            "current_approval_level": a.current_approval_level,
            "required_approval_levels": a.required_approval_levels,
            "rejection_reason": a.rejection_reason,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/applications", status_code=status.HTTP_201_CREATED)
def apply_leave(payload: LeaveApplyRequest, ctx: CurrentContext = Depends(require_permissions("leave:apply")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="Employee profile required to apply for leave")

    lt = db.query(LeaveType).filter(LeaveType.id == payload.leave_type_id, LeaveType.tenant_id == ctx.tenant_id).first()
    if not lt:
        raise HTTPException(status_code=404, detail="Leave type not found")

    days = _calculate_leave_days(db, ctx.tenant_id, payload.start_date, payload.end_date, payload.is_half_day)
    if days <= 0:
        raise HTTPException(status_code=400, detail="Selected range contains only weekends or holidays")

    # Check overlapping leave applications
    overlap = (
        db.query(LeaveApplication)
        .filter(
            LeaveApplication.tenant_id == ctx.tenant_id,
            LeaveApplication.employee_id == ctx.employee.id,
            LeaveApplication.status.in_(["PENDING", "LEVEL1_APPROVED", "APPROVED"]),
            LeaveApplication.start_date <= payload.end_date,
            LeaveApplication.end_date >= payload.start_date,
        )
        .first()
    )
    if overlap:
        raise HTTPException(status_code=409, detail="Overlapping leave request already exists for these dates")

    bal = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.tenant_id == ctx.tenant_id,
            LeaveBalance.employee_id == ctx.employee.id,
            LeaveBalance.leave_type_id == lt.id,
            LeaveBalance.year == payload.start_date.year,
        )
        .first()
    )
    if lt.is_paid and lt.code != "LWP":
        if not bal:
            bal = LeaveBalance(
                tenant_id=ctx.tenant_id,
                employee_id=ctx.employee.id,
                leave_type_id=lt.id,
                year=payload.start_date.year,
                allocated=float(lt.annual_quota),
                accrued=float(lt.annual_quota),
            )
            db.add(bal)
            db.flush()
        available = float(bal.allocated) + float(bal.carried_forward) - float(bal.used) - float(bal.pending)
        if days > available:
            raise HTTPException(status_code=400, detail=f"Insufficient {lt.code} balance (available: {available}, requested: {days})")
        bal.pending = round(float(bal.pending) + days, 2)

    policy = db.query(LeavePolicy).filter(LeavePolicy.tenant_id == ctx.tenant_id, LeavePolicy.leave_type_id == lt.id).first()
    req_levels = 2 if (policy and policy.multi_level_approval) else 1

    app_row = LeaveApplication(
        tenant_id=ctx.tenant_id,
        employee_id=ctx.employee.id,
        leave_type_id=lt.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        days_count=days,
        is_half_day=payload.is_half_day,
        reason=payload.reason,
        required_approval_levels=req_levels,
    )
    db.add(app_row)

    if ctx.employee.reporting_manager_id:
        mgr = db.query(Employee).filter(Employee.id == ctx.employee.reporting_manager_id).first()
        if mgr and mgr.user_id:
            send_notification_sync(
                db,
                ctx.tenant_id,
                mgr.user_id,
                "New Leave Request",
                f"{ctx.employee.first_name} {ctx.employee.last_name} applied for {days} day(s) of {lt.name}.",
                category="LEAVE",
                link="/leave",
            )

    db.commit()
    db.refresh(app_row)
    return app_row


@router.post("/applications/{app_id}/decide")
def decide_leave(app_id: str, payload: LeaveDecisionRequest, ctx: CurrentContext = Depends(require_permissions("leave:approve")), db: Session = Depends(get_db)):
    app_row = db.query(LeaveApplication).filter(LeaveApplication.id == app_id, LeaveApplication.tenant_id == ctx.tenant_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Leave application not found")
    if app_row.status in {"APPROVED", "REJECTED", "CANCELLED"}:
        raise HTTPException(status_code=400, detail="Leave application is already finalized")

    bal = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.tenant_id == ctx.tenant_id,
            LeaveBalance.employee_id == app_row.employee_id,
            LeaveBalance.leave_type_id == app_row.leave_type_id,
            LeaveBalance.year == app_row.start_date.year,
        )
        .first()
    )

    dec = payload.decision.upper()
    if dec == "REJECT":
        app_row.status = "REJECTED"
        app_row.rejection_reason = payload.comment
        if bal:
            bal.pending = max(0.0, round(float(bal.pending) - float(app_row.days_count), 2))
    elif dec == "APPROVE":
        if app_row.current_approval_level < app_row.required_approval_levels:
            app_row.approver_l1_id = ctx.employee.id if ctx.employee else ctx.user.id
            app_row.current_approval_level += 1
            app_row.status = "LEVEL1_APPROVED"
        else:
            if app_row.current_approval_level == 1:
                app_row.approver_l1_id = ctx.employee.id if ctx.employee else ctx.user.id
            else:
                app_row.approver_l2_id = ctx.employee.id if ctx.employee else ctx.user.id
            app_row.status = "APPROVED"
            if bal:
                bal.pending = max(0.0, round(float(bal.pending) - float(app_row.days_count), 2))
                bal.used = round(float(bal.used) + float(app_row.days_count), 2)
    else:
        raise HTTPException(status_code=400, detail="Decision must be APPROVE or REJECT")

    emp = db.query(Employee).filter(Employee.id == app_row.employee_id).first()
    if emp and emp.user_id:
        send_notification_sync(
            db,
            ctx.tenant_id,
            emp.user_id,
            f"Leave Request {app_row.status}",
            f"Your leave from {app_row.start_date} to {app_row.end_date} is now {app_row.status}.",
            category="LEAVE",
            link="/leave",
        )
    db.commit()
    return app_row


@router.post("/applications/{app_id}/cancel")
def cancel_leave(app_id: str, ctx: CurrentContext = Depends(require_permissions("leave:apply")), db: Session = Depends(get_db)):
    app_row = db.query(LeaveApplication).filter(LeaveApplication.id == app_id, LeaveApplication.tenant_id == ctx.tenant_id).first()
    if not app_row:
        raise HTTPException(status_code=404, detail="Leave application not found")
    if ctx.employee and app_row.employee_id != ctx.employee.id and not ctx.has_permission("leave:approve"):
        raise HTTPException(status_code=403, detail="Cannot cancel another employee's leave")
    if app_row.status == "CANCELLED":
        return app_row

    bal = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.tenant_id == ctx.tenant_id,
            LeaveBalance.employee_id == app_row.employee_id,
            LeaveBalance.leave_type_id == app_row.leave_type_id,
            LeaveBalance.year == app_row.start_date.year,
        )
        .first()
    )
    if bal:
        if app_row.status in {"PENDING", "LEVEL1_APPROVED"}:
            bal.pending = max(0.0, round(float(bal.pending) - float(app_row.days_count), 2))
        elif app_row.status == "APPROVED":
            bal.used = max(0.0, round(float(bal.used) - float(app_row.days_count), 2))
    app_row.status = "CANCELLED"
    db.commit()
    return app_row
