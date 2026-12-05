import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, require_permissions
from app.core.database import get_db
from app.core.events import broadcaster
from app.models import (
    Announcement,
    AnnouncementRead,
    Asset,
    Attendance,
    Candidate,
    Department,
    Employee,
    HelpdeskTicket,
    Holiday,
    Interview,
    LeaveApplication,
    Notification,
    NotificationPreference,
    PayrollRun,
    RecruitmentJob,
    Reimbursement,
    TicketComment,
    TrainingProgram,
    WorkflowLog,
    WorkflowRule,
)
from app.services.workflow_engine import execute_workflow_rule, run_all_active_workflows

router = APIRouter(tags=["Helpdesk, Announcements, Notifications, Calendar, Workflows & Reports"])


# --- Helpdesk ---
class TicketCreate(BaseModel):
    category: str
    priority: str = "MEDIUM"
    subject: str
    description: str


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    assigned_to_user_id: Optional[str] = None


class CommentCreate(BaseModel):
    body: str


@router.get("/helpdesk/tickets")
def list_tickets(ctx: CurrentContext = Depends(require_permissions("helpdesk:read")), db: Session = Depends(get_db)):
    q = db.query(HelpdeskTicket).filter(HelpdeskTicket.tenant_id == ctx.tenant_id)
    if not ctx.has_permission("helpdesk:manage") and ctx.employee:
        q = q.filter(HelpdeskTicket.employee_id == ctx.employee.id)
    tickets = q.order_by(HelpdeskTicket.created_at.desc()).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": t.id,
            "ticket_number": t.ticket_number,
            "employee_id": t.employee_id,
            "employee_name": emp_map.get(t.employee_id, ""),
            "category": t.category,
            "priority": t.priority,
            "subject": t.subject,
            "description": t.description,
            "status": t.status,
            "assigned_to_user_id": t.assigned_to_user_id,
            "sla_due_at": t.sla_due_at,
            "resolved_at": t.resolved_at,
            "created_at": t.created_at,
        }
        for t in tickets
    ]


@router.post("/helpdesk/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(payload: TicketCreate, ctx: CurrentContext = Depends(require_permissions("helpdesk:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="Employee profile required")
    cnt = db.query(HelpdeskTicket).filter(HelpdeskTicket.tenant_id == ctx.tenant_id).count() + 1
    sla_hours = 4 if payload.priority == "URGENT" else 12 if payload.priority == "HIGH" else 24
    t = HelpdeskTicket(
        tenant_id=ctx.tenant_id,
        ticket_number=f"HD-{date.today().year}-{cnt:04d}",
        employee_id=ctx.employee.id,
        category=payload.category,
        priority=payload.priority,
        subject=payload.subject,
        description=payload.description,
        sla_due_at=datetime.now(timezone.utc) + timedelta(hours=sla_hours),
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@router.patch("/helpdesk/tickets/{ticket_id}")
def update_ticket(ticket_id: str, payload: TicketUpdate, ctx: CurrentContext = Depends(require_permissions("helpdesk:manage")), db: Session = Depends(get_db)):
    t = db.query(HelpdeskTicket).filter(HelpdeskTicket.id == ticket_id, HelpdeskTicket.tenant_id == ctx.tenant_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if payload.status:
        t.status = payload.status
        if payload.status in {"RESOLVED", "CLOSED"}:
            t.resolved_at = datetime.now(timezone.utc)
    if payload.assigned_to_user_id:
        t.assigned_to_user_id = payload.assigned_to_user_id
    db.commit()
    return t


@router.get("/helpdesk/tickets/{ticket_id}/comments")
def list_ticket_comments(ticket_id: str, ctx: CurrentContext = Depends(require_permissions("helpdesk:read")), db: Session = Depends(get_db)):
    return db.query(TicketComment).filter(TicketComment.ticket_id == ticket_id, TicketComment.tenant_id == ctx.tenant_id).order_by(TicketComment.created_at.asc()).all()


@router.post("/helpdesk/tickets/{ticket_id}/comments", status_code=status.HTTP_201_CREATED)
def add_ticket_comment(ticket_id: str, payload: CommentCreate, ctx: CurrentContext = Depends(require_permissions("helpdesk:write")), db: Session = Depends(get_db)):
    c = TicketComment(tenant_id=ctx.tenant_id, ticket_id=ticket_id, author_user_id=ctx.user.id, body=payload.body)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


# --- Announcements ---
class AnnouncementCreate(BaseModel):
    title: str
    content: str
    category: str = "COMPANY"
    department_id: Optional[str] = None
    is_pinned: bool = False
    expires_on: Optional[date] = None


@router.get("/announcements")
def list_announcements(ctx: CurrentContext = Depends(require_permissions("announcements:read")), db: Session = Depends(get_db)):
    anns = db.query(Announcement).filter(Announcement.tenant_id == ctx.tenant_id).order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc()).all()
    read_ids = {r.announcement_id for r in db.query(AnnouncementRead).filter(AnnouncementRead.user_id == ctx.user.id).all()}
    return [
        {
            "id": a.id,
            "title": a.title,
            "content": a.content,
            "category": a.category,
            "department_id": a.department_id,
            "is_pinned": a.is_pinned,
            "created_at": a.created_at,
            "is_read": a.id in read_ids,
        }
        for a in anns
    ]


@router.post("/announcements", status_code=status.HTTP_201_CREATED)
def create_announcement(payload: AnnouncementCreate, ctx: CurrentContext = Depends(require_permissions("announcements:write")), db: Session = Depends(get_db)):
    a = Announcement(tenant_id=ctx.tenant_id, published_by=ctx.user.id, **payload.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.post("/announcements/{ann_id}/read")
def mark_announcement_read(ann_id: str, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    exists = db.query(AnnouncementRead).filter(AnnouncementRead.announcement_id == ann_id, AnnouncementRead.user_id == ctx.user.id).first()
    if not exists:
        db.add(AnnouncementRead(tenant_id=ctx.tenant_id, announcement_id=ann_id, user_id=ctx.user.id))
        db.commit()
    return {"read": True}


# --- Notifications & Real-Time SSE ---
@router.get("/notifications")
def list_notifications(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter(Notification.tenant_id == ctx.tenant_id, Notification.user_id == ctx.user.id, Notification.channel == "IN_APP")
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread = sum(1 for n in items if not n.is_read)
    return {"unread_count": unread, "items": items}


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == ctx.user.id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == ctx.user.id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.get("/notifications/preferences")
def get_notification_prefs(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == ctx.user.id).first()
    if not pref:
        pref = NotificationPreference(tenant_id=ctx.tenant_id, user_id=ctx.user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


@router.put("/notifications/preferences")
def update_notification_prefs(
    in_app_enabled: bool = True,
    email_enabled: bool = True,
    sms_enabled: bool = False,
    whatsapp_enabled: bool = False,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == ctx.user.id).first()
    if not pref:
        pref = NotificationPreference(tenant_id=ctx.tenant_id, user_id=ctx.user.id)
        db.add(pref)
    pref.in_app_enabled = in_app_enabled
    pref.email_enabled = email_enabled
    pref.sms_enabled = sms_enabled
    pref.whatsapp_enabled = whatsapp_enabled
    db.commit()
    return pref


@router.get("/notifications/stream")
async def stream_notifications(ctx: CurrentContext = Depends(get_current_context)):
    return StreamingResponse(broadcaster.subscribe(ctx.tenant_id, ctx.user.id), media_type="text/event-stream")


# --- HR Calendar ---
@router.get("/calendar")
def get_hr_calendar(month: Optional[int] = None, year: Optional[int] = None, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    today = date.today()
    m = month or today.month
    y = year or today.year
    events = []

    for h in db.query(Holiday).filter(Holiday.tenant_id == ctx.tenant_id).all():
        if h.date.month == m and h.date.year == y:
            events.append({"date": str(h.date), "type": "HOLIDAY", "title": h.name, "badge": h.holiday_type})

    for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.status == "ACTIVE", Employee.deleted_at.is_(None)).all():
        if e.date_of_birth and e.date_of_birth.month == m:
            events.append({"date": f"{y}-{m:02d}-{e.date_of_birth.day:02d}", "type": "BIRTHDAY", "title": f"{e.first_name} {e.last_name}'s Birthday", "badge": "CELEBRATION"})
        if e.date_of_joining.month == m and e.date_of_joining.year < y:
            yrs = y - e.date_of_joining.year
            events.append({"date": f"{y}-{m:02d}-{e.date_of_joining.day:02d}", "type": "ANNIVERSARY", "title": f"{e.first_name} {e.last_name} ({yrs} yr Anniversary)", "badge": "MILESTONE"})

    for la in db.query(LeaveApplication).filter(LeaveApplication.tenant_id == ctx.tenant_id, LeaveApplication.status == "APPROVED").all():
        if la.start_date.month == m and la.start_date.year == y:
            events.append({"date": str(la.start_date), "type": "LEAVE", "title": f"Approved Leave ({float(la.days_count)}d)", "badge": "LEAVE"})

    for iv in db.query(Interview).filter(Interview.tenant_id == ctx.tenant_id).all():
        if iv.scheduled_at.month == m and iv.scheduled_at.year == y:
            events.append({"date": str(iv.scheduled_at.date()), "type": "INTERVIEW", "title": f"Interview: {iv.round_name}", "badge": "ATS"})

    for tp in db.query(TrainingProgram).filter(TrainingProgram.tenant_id == ctx.tenant_id).all():
        if tp.start_date.month == m and tp.start_date.year == y:
            events.append({"date": str(tp.start_date), "type": "TRAINING", "title": tp.title, "badge": "L&D"})

    events.append({"date": f"{y}-{m:02d}-28", "type": "PAYROLL", "title": "Monthly Salary Disbursement Date", "badge": "PAYROLL"})
    events.sort(key=lambda x: x["date"])
    return {"month": m, "year": y, "events": events}


# --- Automation Workflows ---
class WorkflowCreate(BaseModel):
    name: str
    trigger_event: str
    cron_schedule: Optional[str] = "0 9 * * *"
    action_type: str
    config_json: dict = {}


@router.get("/workflows")
def list_workflows(ctx: CurrentContext = Depends(require_permissions("workflows:manage")), db: Session = Depends(get_db)):
    rules = db.query(WorkflowRule).filter(WorkflowRule.tenant_id == ctx.tenant_id).all()
    logs = db.query(WorkflowLog).filter(WorkflowLog.tenant_id == ctx.tenant_id).order_by(WorkflowLog.created_at.desc()).limit(30).all()
    return {"rules": rules, "logs": logs}


@router.post("/workflows", status_code=status.HTTP_201_CREATED)
def create_workflow(payload: WorkflowCreate, ctx: CurrentContext = Depends(require_permissions("workflows:manage")), db: Session = Depends(get_db)):
    rule = WorkflowRule(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/workflows/{rule_id}/run")
def run_workflow_now(rule_id: str, ctx: CurrentContext = Depends(require_permissions("workflows:manage")), db: Session = Depends(get_db)):
    rule = db.query(WorkflowRule).filter(WorkflowRule.id == rule_id, WorkflowRule.tenant_id == ctx.tenant_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Workflow rule not found")
    log = execute_workflow_rule(db, ctx.tenant_id, rule)
    db.commit()
    return log


@router.post("/workflows/run-all")
def run_all_workflows_now(ctx: CurrentContext = Depends(require_permissions("workflows:manage")), db: Session = Depends(get_db)):
    logs = run_all_active_workflows(db, ctx.tenant_id)
    db.commit()
    return {"executed": len(logs), "logs": logs}


# --- Dashboard Overview & Reports/Analytics ---
@router.get("/analytics/dashboard")
def get_dashboard_overview(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    today = date.today()
    emps = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).all()
    active_emps = [e for e in emps if e.status == "ACTIVE"]
    exited_emps = [e for e in emps if e.status == "EXITED"]

    depts = db.query(Department).filter(Department.tenant_id == ctx.tenant_id, Department.deleted_at.is_(None)).all()
    dept_dist = [
        {
            "department": d.name,
            "count": sum(1 for e in active_emps if e.department_id == d.id),
        }
        for d in depts
    ]

    # Attendance last 7 days
    att_trend = []
    for off in range(6, -1, -1):
        day = today - timedelta(days=off)
        day_rows = db.query(Attendance).filter(Attendance.tenant_id == ctx.tenant_id, Attendance.date == day).all()
        present = sum(1 for a in day_rows if a.status == "PRESENT")
        late = sum(1 for a in day_rows if a.is_late)
        att_trend.append({"date": day.strftime("%d %b"), "present": present, "late": late})

    pending_leaves = db.query(LeaveApplication).filter(LeaveApplication.tenant_id == ctx.tenant_id, LeaveApplication.status.in_(["PENDING", "LEVEL1_APPROVED"])).all()
    pending_expenses = db.query(Reimbursement).filter(Reimbursement.tenant_id == ctx.tenant_id, Reimbursement.status == "PENDING").all()
    open_tickets = db.query(HelpdeskTicket).filter(HelpdeskTicket.tenant_id == ctx.tenant_id, HelpdeskTicket.status.in_(["OPEN", "IN_PROGRESS"])).count()

    # Recruitment funnel
    cands = db.query(Candidate).filter(Candidate.tenant_id == ctx.tenant_id).all()
    funnel = {}
    for st in ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "OFFER_RELEASED", "HIRED"]:
        funnel[st] = sum(1 for c in cands if c.stage == st)

    # Payroll history
    runs = (
        db.query(PayrollRun)
        .filter(PayrollRun.tenant_id == ctx.tenant_id)
        .order_by(PayrollRun.year.asc(), PayrollRun.month.asc())
        .limit(6)
        .all()
    )
    payroll_trend = [
        {"period": f"{r.month:02d}/{r.year}", "gross": float(r.total_gross), "net": float(r.total_net), "status": r.status}
        for r in runs
    ]

    birthdays = [
        {"name": f"{e.first_name} {e.last_name}", "date": f"{e.date_of_birth.day:02d} {e.date_of_birth.strftime('%b')}"}
        for e in active_emps
        if e.date_of_birth and e.date_of_birth.month == today.month
    ]

    anns = db.query(Announcement).filter(Announcement.tenant_id == ctx.tenant_id).order_by(Announcement.created_at.desc()).limit(5).all()

    return {
        "kpis": {
            "total_employees": len(active_emps),
            "exited_employees": len(exited_emps),
            "open_positions": db.query(RecruitmentJob).filter(RecruitmentJob.tenant_id == ctx.tenant_id, RecruitmentJob.status == "OPEN").count(),
            "pending_approvals": len(pending_leaves) + len(pending_expenses),
            "open_tickets": open_tickets,
            "total_assets": db.query(Asset).filter(Asset.tenant_id == ctx.tenant_id, Asset.deleted_at.is_(None)).count(),
            "latest_payroll_net": float(runs[-1].total_net) if runs else 0.0,
        },
        "department_distribution": dept_dist,
        "attendance_trend": att_trend,
        "recruitment_pipeline": [{"stage": k, "count": v} for k, v in funnel.items()],
        "payroll_trend": payroll_trend,
        "upcoming_birthdays": birthdays,
        "recent_announcements": [{"id": a.id, "title": a.title, "category": a.category, "created_at": a.created_at} for a in anns],
        "pending_leave_count": len(pending_leaves),
        "pending_expense_count": len(pending_expenses),
    }


@router.get("/reports/export/{report_type}")
def export_report(
    report_type: str,
    fmt: str = "csv",
    ctx: CurrentContext = Depends(require_permissions("reports:read")),
    db: Session = Depends(get_db),
):
    rows = []
    headers = []
    if report_type == "headcount":
        headers = ["Employee Code", "Name", "Email", "Status", "DOJ", "Work Location"]
        for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).all():
            rows.append([e.employee_code, f"{e.first_name} {e.last_name}", e.work_email, e.status, str(e.date_of_joining), e.work_location or ""])
    elif report_type == "payroll":
        headers = ["Period", "Employees", "Gross (INR)", "Deductions (INR)", "Net (INR)", "Status"]
        for r in db.query(PayrollRun).filter(PayrollRun.tenant_id == ctx.tenant_id).all():
            rows.append([f"{r.month:02d}/{r.year}", r.total_employees, float(r.total_gross), float(r.total_deductions), float(r.total_net), r.status])
    elif report_type == "attendance":
        headers = ["Date", "Employee ID", "Status", "Work Minutes", "Overtime Minutes", "Late"]
        for a in db.query(Attendance).filter(Attendance.tenant_id == ctx.tenant_id).order_by(Attendance.date.desc()).limit(500).all():
            rows.append([str(a.date), a.employee_id, a.status, a.work_minutes, a.overtime_minutes, str(a.is_late)])
    else:
        raise HTTPException(status_code=400, detail="Unsupported report type")

    if fmt.lower() == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = report_type.title()
        ws.append(headers)
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=ydm_{report_type}_report.xlsx"},
        )

    buf_csv = io.StringIO()
    w = csv.writer(buf_csv)
    w.writerow(headers)
    w.writerows(rows)
    return Response(
        content=buf_csv.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ydm_{report_type}_report.csv"},
    )
