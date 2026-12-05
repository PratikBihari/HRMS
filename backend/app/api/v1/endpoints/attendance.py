from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, get_scoped_employee_ids, require_permissions
from app.core.database import get_db
from app.models import (
    Attendance,
    AttendanceCorrection,
    Employee,
    Holiday,
    Shift,
    ShiftAssignment,
    ShiftSwapRequest,
)
from app.services.notification_service import send_notification_sync

router = APIRouter(prefix="/attendance", tags=["Attendance, Shifts & Holidays"])


class CheckInRequest(BaseModel):
    source: str = "WEB"  # WEB, MOBILE, GPS, BIOMETRIC
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    notes: Optional[str] = None


class CorrectionCreate(BaseModel):
    date: date
    requested_check_in: datetime
    requested_check_out: datetime
    reason: str


class CorrectionReview(BaseModel):
    status: str  # APPROVED, REJECTED
    review_comment: Optional[str] = None


class HolidayCreate(BaseModel):
    name: str
    date: date
    holiday_type: str = "PUBLIC"
    branch_id: Optional[str] = None
    description: Optional[str] = None


class ShiftCreate(BaseModel):
    name: str
    code: str
    start_time: time
    end_time: time
    grace_minutes: int = 15
    break_minutes: int = 60
    min_half_day_minutes: int = 240
    min_full_day_minutes: int = 480
    is_night_shift: bool = False
    is_rotational: bool = False
    weekly_offs: list[int] = [5, 6]


class ShiftAssignRequest(BaseModel):
    employee_id: str
    shift_id: str
    effective_from: date
    effective_to: Optional[date] = None


class ShiftSwapCreate(BaseModel):
    target_employee_id: Optional[str] = None
    requested_shift_id: str
    swap_date: date
    reason: str


@router.post("/check-in")
def check_in(payload: CheckInRequest, ctx: CurrentContext = Depends(require_permissions("attendance:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="No employee profile linked to user")

    now_utc = datetime.now(timezone.utc)
    ist_now = now_utc + timedelta(hours=5, minutes=30)
    today_ist = ist_now.date()

    existing = (
        db.query(Attendance)
        .filter(Attendance.tenant_id == ctx.tenant_id, Attendance.employee_id == ctx.employee.id, Attendance.date == today_ist)
        .first()
    )
    if existing and existing.check_in:
        raise HTTPException(status_code=400, detail="Already checked in for today")

    assign = (
        db.query(ShiftAssignment)
        .filter(ShiftAssignment.tenant_id == ctx.tenant_id, ShiftAssignment.employee_id == ctx.employee.id, ShiftAssignment.is_active.is_(True))
        .first()
    )
    shift = db.query(Shift).filter(Shift.id == assign.shift_id).first() if assign else None
    is_late = False
    if shift:
        grace_dt = datetime.combine(today_ist, shift.start_time) + timedelta(minutes=shift.grace_minutes)
        if ist_now.replace(tzinfo=None) > grace_dt:
            is_late = True

    rec = Attendance(
        tenant_id=ctx.tenant_id,
        employee_id=ctx.employee.id,
        date=today_ist,
        shift_id=shift.id if shift else None,
        check_in=now_utc,
        source=payload.source,
        gps_lat=payload.gps_lat,
        gps_lng=payload.gps_lng,
        is_late=is_late,
        status="PRESENT",
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.post("/check-out")
def check_out(ctx: CurrentContext = Depends(require_permissions("attendance:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="No employee profile linked to user")

    now_utc = datetime.now(timezone.utc)
    today_ist = (now_utc + timedelta(hours=5, minutes=30)).date()
    rec = (
        db.query(Attendance)
        .filter(Attendance.tenant_id == ctx.tenant_id, Attendance.employee_id == ctx.employee.id, Attendance.date == today_ist)
        .first()
    )
    if not rec or not rec.check_in:
        raise HTTPException(status_code=400, detail="No active check-in found for today")

    ci = rec.check_in if rec.check_in.tzinfo else rec.check_in.replace(tzinfo=timezone.utc)
    if rec.break_start:
        bs = rec.break_start if rec.break_start.tzinfo else rec.break_start.replace(tzinfo=timezone.utc)
        rec.break_minutes += max(0, int((now_utc - bs).total_seconds() // 60))
        rec.break_start = None

    total_mins = max(0, int((now_utc - ci).total_seconds() // 60) - rec.break_minutes)
    rec.check_out = now_utc
    rec.work_minutes = total_mins

    shift = db.query(Shift).filter(Shift.id == rec.shift_id).first() if rec.shift_id else None
    full_day_mins = shift.min_full_day_minutes if shift else 480
    half_day_mins = shift.min_half_day_minutes if shift else 240

    if total_mins < half_day_mins:
        rec.status = "ABSENT"
    elif total_mins < full_day_mins:
        rec.status = "HALF_DAY"
        rec.is_early_departure = True
    else:
        rec.status = "PRESENT"
        rec.overtime_minutes = max(0, total_mins - full_day_mins)

    db.commit()
    db.refresh(rec)
    return rec


@router.post("/break/toggle")
def toggle_break(ctx: CurrentContext = Depends(require_permissions("attendance:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="No employee profile linked")
    now_utc = datetime.now(timezone.utc)
    today_ist = (now_utc + timedelta(hours=5, minutes=30)).date()
    rec = (
        db.query(Attendance)
        .filter(Attendance.tenant_id == ctx.tenant_id, Attendance.employee_id == ctx.employee.id, Attendance.date == today_ist)
        .first()
    )
    if not rec or not rec.check_in or rec.check_out:
        raise HTTPException(status_code=400, detail="Must be checked in and not checked out to toggle break")

    if rec.break_start is None:
        rec.break_start = now_utc
        state = "ON_BREAK"
    else:
        bs = rec.break_start if rec.break_start.tzinfo else rec.break_start.replace(tzinfo=timezone.utc)
        rec.break_minutes += max(0, int((now_utc - bs).total_seconds() // 60))
        rec.break_start = None
        state = "WORKING"
    db.commit()
    return {"state": state, "break_minutes": rec.break_minutes}


@router.get("/records")
def list_attendance_records(
    month: Optional[int] = Query(default=None, ge=1, le=12),
    year: Optional[int] = Query(default=None, ge=2020, le=2100),
    employee_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_permissions("attendance:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Attendance).filter(Attendance.tenant_id == ctx.tenant_id)
    scoped_ids = get_scoped_employee_ids(db, ctx)
    if scoped_ids is not None:
        q = q.filter(Attendance.employee_id.in_(scoped_ids))
    if employee_id:
        q = q.filter(Attendance.employee_id == employee_id)
    if month and year:
        import calendar

        last_day = calendar.monthrange(year, month)[1]
        q = q.filter(Attendance.date >= date(year, month, 1), Attendance.date <= date(year, month, last_day))

    rows = q.order_by(Attendance.date.desc()).limit(300).all()
    emp_map = {
        e.id: {"name": f"{e.first_name} {e.last_name}", "code": e.employee_code}
        for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()
    }
    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_name": emp_map.get(r.employee_id, {}).get("name", ""),
            "employee_code": emp_map.get(r.employee_id, {}).get("code", ""),
            "date": r.date,
            "check_in": r.check_in,
            "check_out": r.check_out,
            "break_minutes": r.break_minutes,
            "work_minutes": r.work_minutes,
            "overtime_minutes": r.overtime_minutes,
            "status": r.status,
            "source": r.source,
            "is_late": r.is_late,
            "is_early_departure": r.is_early_departure,
            "on_break": r.break_start is not None,
        }
        for r in rows
    ]


@router.get("/corrections")
def list_corrections(ctx: CurrentContext = Depends(require_permissions("attendance:read")), db: Session = Depends(get_db)):
    q = db.query(AttendanceCorrection).filter(AttendanceCorrection.tenant_id == ctx.tenant_id)
    scoped_ids = get_scoped_employee_ids(db, ctx)
    if scoped_ids is not None:
        q = q.filter(AttendanceCorrection.employee_id.in_(scoped_ids))
    rows = q.order_by(AttendanceCorrection.created_at.desc()).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_name": emp_map.get(r.employee_id, ""),
            "date": r.date,
            "requested_check_in": r.requested_check_in,
            "requested_check_out": r.requested_check_out,
            "reason": r.reason,
            "status": r.status,
            "review_comment": r.review_comment,
        }
        for r in rows
    ]


@router.post("/corrections", status_code=status.HTTP_201_CREATED)
def submit_correction(payload: CorrectionCreate, ctx: CurrentContext = Depends(require_permissions("attendance:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="Employee profile required")
    att = (
        db.query(Attendance)
        .filter(Attendance.tenant_id == ctx.tenant_id, Attendance.employee_id == ctx.employee.id, Attendance.date == payload.date)
        .first()
    )
    corr = AttendanceCorrection(
        tenant_id=ctx.tenant_id,
        employee_id=ctx.employee.id,
        attendance_id=att.id if att else None,
        date=payload.date,
        requested_check_in=payload.requested_check_in,
        requested_check_out=payload.requested_check_out,
        reason=payload.reason,
    )
    db.add(corr)
    db.commit()
    db.refresh(corr)
    return corr


@router.post("/corrections/{correction_id}/review")
def review_correction(
    correction_id: str,
    payload: CorrectionReview,
    ctx: CurrentContext = Depends(require_permissions("attendance:approve")),
    db: Session = Depends(get_db),
):
    corr = db.query(AttendanceCorrection).filter(AttendanceCorrection.id == correction_id, AttendanceCorrection.tenant_id == ctx.tenant_id).first()
    if not corr:
        raise HTTPException(status_code=404, detail="Correction request not found")
    corr.status = payload.status.upper()
    corr.reviewed_by = ctx.user.id
    corr.review_comment = payload.review_comment

    if corr.status == "APPROVED":
        att = (
            db.query(Attendance)
            .filter(Attendance.tenant_id == ctx.tenant_id, Attendance.employee_id == corr.employee_id, Attendance.date == corr.date)
            .first()
        )
        ci = corr.requested_check_in if corr.requested_check_in.tzinfo else corr.requested_check_in.replace(tzinfo=timezone.utc)
        co = corr.requested_check_out if corr.requested_check_out.tzinfo else corr.requested_check_out.replace(tzinfo=timezone.utc)
        work_mins = max(0, int((co - ci).total_seconds() // 60) - 60)
        if not att:
            att = Attendance(
                tenant_id=ctx.tenant_id,
                employee_id=corr.employee_id,
                date=corr.date,
                check_in=ci,
                check_out=co,
                work_minutes=work_mins,
                status="PRESENT",
                source="CORRECTION",
            )
            db.add(att)
        else:
            att.check_in = ci
            att.check_out = co
            att.work_minutes = work_mins
            att.status = "PRESENT"

    emp = db.query(Employee).filter(Employee.id == corr.employee_id).first()
    if emp and emp.user_id:
        send_notification_sync(db, ctx.tenant_id, emp.user_id, f"Attendance Correction {corr.status}", f"Your attendance regularization for {corr.date} was {corr.status.lower()}.", category="ATTENDANCE", link="/attendance")
    db.commit()
    return corr


@router.get("/holidays")
def list_holidays(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return db.query(Holiday).filter(Holiday.tenant_id == ctx.tenant_id).order_by(Holiday.date.asc()).all()


@router.post("/holidays", status_code=status.HTTP_201_CREATED)
def create_holiday(payload: HolidayCreate, ctx: CurrentContext = Depends(require_permissions("leave:manage_policy")), db: Session = Depends(get_db)):
    h = Holiday(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(h)
    db.commit()
    db.refresh(h)
    return h


@router.get("/shifts")
def list_shifts(ctx: CurrentContext = Depends(require_permissions("shifts:read")), db: Session = Depends(get_db)):
    return db.query(Shift).filter(Shift.tenant_id == ctx.tenant_id).all()


@router.post("/shifts", status_code=status.HTTP_201_CREATED)
def create_shift(payload: ShiftCreate, ctx: CurrentContext = Depends(require_permissions("shifts:write")), db: Session = Depends(get_db)):
    s = Shift(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("/shifts/assignments")
def list_shift_assignments(ctx: CurrentContext = Depends(require_permissions("shifts:read")), db: Session = Depends(get_db)):
    assigns = db.query(ShiftAssignment).filter(ShiftAssignment.tenant_id == ctx.tenant_id, ShiftAssignment.is_active.is_(True)).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    shift_map = {s.id: s for s in db.query(Shift).filter(Shift.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": emp_map.get(a.employee_id, ""),
            "shift_id": a.shift_id,
            "shift_name": shift_map[a.shift_id].name if a.shift_id in shift_map else "",
            "shift_code": shift_map[a.shift_id].code if a.shift_id in shift_map else "",
            "start_time": str(shift_map[a.shift_id].start_time) if a.shift_id in shift_map else "",
            "end_time": str(shift_map[a.shift_id].end_time) if a.shift_id in shift_map else "",
            "weekly_offs": shift_map[a.shift_id].weekly_offs if a.shift_id in shift_map else [],
            "effective_from": a.effective_from,
            "effective_to": a.effective_to,
        }
        for a in assigns
    ]


@router.post("/shifts/assignments", status_code=status.HTTP_201_CREATED)
def assign_shift(payload: ShiftAssignRequest, ctx: CurrentContext = Depends(require_permissions("shifts:write")), db: Session = Depends(get_db)):
    db.query(ShiftAssignment).filter(
        ShiftAssignment.tenant_id == ctx.tenant_id,
        ShiftAssignment.employee_id == payload.employee_id,
        ShiftAssignment.is_active.is_(True),
    ).update({"is_active": False})
    sa = ShiftAssignment(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(sa)
    db.commit()
    db.refresh(sa)
    return sa


@router.get("/shifts/swaps")
def list_shift_swaps(ctx: CurrentContext = Depends(require_permissions("shifts:read")), db: Session = Depends(get_db)):
    return db.query(ShiftSwapRequest).filter(ShiftSwapRequest.tenant_id == ctx.tenant_id).order_by(ShiftSwapRequest.created_at.desc()).all()


@router.post("/shifts/swaps", status_code=status.HTTP_201_CREATED)
def request_shift_swap(payload: ShiftSwapCreate, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="Employee profile required")
    req = ShiftSwapRequest(
        tenant_id=ctx.tenant_id,
        requester_employee_id=ctx.employee.id,
        target_employee_id=payload.target_employee_id,
        requested_shift_id=payload.requested_shift_id,
        swap_date=payload.swap_date,
        reason=payload.reason,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.post("/shifts/swaps/{swap_id}/{decision}")
def decide_shift_swap(swap_id: str, decision: str, ctx: CurrentContext = Depends(require_permissions("shifts:write")), db: Session = Depends(get_db)):
    sw = db.query(ShiftSwapRequest).filter(ShiftSwapRequest.id == swap_id, ShiftSwapRequest.tenant_id == ctx.tenant_id).first()
    if not sw:
        raise HTTPException(status_code=404, detail="Shift swap request not found")
    sw.status = "APPROVED" if decision.lower() == "approve" else "REJECTED"
    sw.reviewed_by = ctx.user.id
    db.commit()
    return sw
