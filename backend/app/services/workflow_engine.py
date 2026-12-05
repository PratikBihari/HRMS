from datetime import date, datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from app.models import (
    Employee,
    EmployeeDocument,
    LeaveBalance,
    LeaveType,
    User,
    UserRole,
    Role,
    WorkflowLog,
    WorkflowRule,
)
from app.services.notification_service import send_notification_sync


def execute_workflow_rule(db: Session, tenant_id: str, rule: WorkflowRule) -> WorkflowLog:
    today = date.today()
    processed = 0
    details = []

    if rule.trigger_event == "LEAVE_ACCRUAL":
        leave_types = (
            db.query(LeaveType)
            .filter(LeaveType.tenant_id == tenant_id, LeaveType.accrual_frequency == "MONTHLY")
            .all()
        )
        employees = (
            db.query(Employee)
            .filter(Employee.tenant_id == tenant_id, Employee.status == "ACTIVE", Employee.deleted_at.is_(None))
            .all()
        )
        for emp in employees:
            for lt in leave_types:
                bal = (
                    db.query(LeaveBalance)
                    .filter(
                        LeaveBalance.tenant_id == tenant_id,
                        LeaveBalance.employee_id == emp.id,
                        LeaveBalance.leave_type_id == lt.id,
                        LeaveBalance.year == today.year,
                    )
                    .first()
                )
                monthly_inc = round(float(lt.annual_quota) / 12.0, 2)
                if bal:
                    bal.accrued = round(float(bal.accrued) + monthly_inc, 2)
                    processed += 1
        details.append(f"Accrued monthly leave quotas across {processed} employee-leave balances.")

    elif rule.trigger_event == "PROBATION_DUE":
        window = today + timedelta(days=7)
        due_emps = (
            db.query(Employee)
            .filter(
                Employee.tenant_id == tenant_id,
                Employee.status == "ACTIVE",
                Employee.confirmation_date.is_(None),
                Employee.probation_end_date.is_not(None),
                Employee.probation_end_date <= window,
            )
            .all()
        )
        hr_users = (
            db.query(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .filter(User.tenant_id == tenant_id, Role.name.in_(["HR Admin", "Organization Admin"]))
            .all()
        )
        for emp in due_emps:
            for (uid,) in hr_users:
                send_notification_sync(
                    db,
                    tenant_id,
                    uid,
                    "Probation Confirmation Due",
                    f"{emp.first_name} {emp.last_name} ({emp.employee_code}) probation ends on {emp.probation_end_date}.",
                    category="WORKFLOW",
                    link="/employees",
                )
            processed += 1
        details.append(f"Sent probation reminders for {processed} employees.")

    elif rule.trigger_event == "BIRTHDAY_ANNIVERSARY":
        emps = (
            db.query(Employee)
            .filter(Employee.tenant_id == tenant_id, Employee.status == "ACTIVE", Employee.deleted_at.is_(None))
            .all()
        )
        for emp in emps:
            if emp.date_of_birth and emp.date_of_birth.month == today.month and emp.date_of_birth.day == today.day:
                if emp.user_id:
                    send_notification_sync(
                        db, tenant_id, emp.user_id, "Happy Birthday!", f"Warm birthday wishes from YDM HRMS, {emp.first_name}!", category="CELEBRATION"
                    )
                processed += 1
            if emp.date_of_joining.month == today.month and emp.date_of_joining.day == today.day and emp.date_of_joining.year < today.year:
                years = today.year - emp.date_of_joining.year
                if emp.user_id:
                    send_notification_sync(
                        db, tenant_id, emp.user_id, f"Happy {years}-Year Work Anniversary!", f"Thank you for {years} wonderful year(s) with us!", category="CELEBRATION"
                    )
                processed += 1
        details.append(f"Processed {processed} birthday/anniversary notifications.")

    elif rule.trigger_event == "DOC_EXPIRY":
        cutoff = today + timedelta(days=30)
        exp_docs = (
            db.query(EmployeeDocument)
            .filter(
                EmployeeDocument.tenant_id == tenant_id,
                EmployeeDocument.expiry_date.is_not(None),
                EmployeeDocument.expiry_date <= cutoff,
                EmployeeDocument.deleted_at.is_(None),
            )
            .all()
        )
        for doc in exp_docs:
            if doc.employee_id:
                emp = db.query(Employee).filter(Employee.id == doc.employee_id).first()
                if emp and emp.user_id:
                    send_notification_sync(
                        db,
                        tenant_id,
                        emp.user_id,
                        "Document Expiry Alert",
                        f"Your document '{doc.title}' expires on {doc.expiry_date}. Please renew.",
                        category="DOCUMENT",
                        link="/documents",
                    )
            processed += 1
        details.append(f"Flagged {processed} expiring documents.")

    elif rule.trigger_event == "PAYROLL_REMINDER":
        payroll_users = (
            db.query(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .filter(User.tenant_id == tenant_id, Role.name.in_(["Payroll Admin", "Organization Admin"]))
            .all()
        )
        for (uid,) in payroll_users:
            send_notification_sync(
                db,
                tenant_id,
                uid,
                "Monthly Payroll Cutoff Reminder",
                f"Please finalize attendance, LOP, and reimbursements before running {today.strftime('%B %Y')} payroll.",
                category="PAYROLL",
                link="/payroll",
            )
            processed += 1
        details.append(f"Notified {processed} payroll administrators.")

    rule.last_run_at = datetime.now(timezone.utc)
    log = WorkflowLog(
        tenant_id=tenant_id,
        workflow_rule_id=rule.id,
        trigger_event=rule.trigger_event,
        status="SUCCESS",
        items_processed=processed,
        details=" ".join(details) or "Executed successfully",
    )
    db.add(log)
    db.flush()
    return log


def run_all_active_workflows(db: Session, tenant_id: str) -> List[WorkflowLog]:
    rules = (
        db.query(WorkflowRule)
        .filter(WorkflowRule.tenant_id == tenant_id, WorkflowRule.is_active.is_(True))
        .all()
    )
    return [execute_workflow_rule(db, tenant_id, r) for r in rules]
