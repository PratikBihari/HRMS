import csv
import io
from datetime import date
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, log_audit, require_permissions
from app.core.database import get_db
from app.core.security import decrypt_pii
from app.core.storage import storage_service
from app.models import (
    Employee,
    EmployeeBankDetail,
    EmployeeLoan,
    FullAndFinalSettlement,
    Organization,
    PayrollRecord,
    PayrollRun,
    PayrollStatutoryRule,
    Payslip,
    SalaryComponent,
    SalaryStructure,
)
from app.services.notification_service import send_notification_sync
from app.services.payroll_engine import (
    compute_fnf_settlement,
    finalize_payroll_run,
    generate_payslip_pdf,
    run_payroll_preview,
)

router = APIRouter(prefix="/payroll", tags=["Indian Payroll & Payslips"])


class SalaryStructureCreate(BaseModel):
    employee_id: str
    name: str
    effective_from: date
    ctc_annual: float
    basic_monthly: float
    hra_monthly: float = 0.0
    da_monthly: float = 0.0
    conveyance_monthly: float = 0.0
    special_allowance_monthly: float = 0.0
    other_allowances_json: dict = {}
    pf_applicable: bool = True
    esi_applicable: bool = True
    pt_applicable: bool = True


class StatutoryRulePayload(BaseModel):
    rule_type: str  # PF, ESI, PT, TDS_NEW, TDS_OLD, GRATUITY
    state: str = "ALL"
    effective_from: date
    effective_to: Optional[date] = None
    config_json: dict


class LoanCreatePayload(BaseModel):
    employee_id: str
    loan_type: str = "SALARY_ADVANCE"
    principal_amount: float
    monthly_emi: float
    disbursed_on: date


class PayrollPreviewRequest(BaseModel):
    month: int
    year: int
    employee_adjustments: Optional[Dict[str, dict]] = None


class HoldRecordRequest(BaseModel):
    is_on_hold: bool
    hold_reason: Optional[str] = None


class FnfRequest(BaseModel):
    employee_id: str
    last_working_date: date
    deductions_and_recoveries: float = 0.0


@router.get("/components")
def list_salary_components(ctx: CurrentContext = Depends(require_permissions("payroll:read")), db: Session = Depends(get_db)):
    return db.query(SalaryComponent).filter(SalaryComponent.tenant_id == ctx.tenant_id).all()


@router.get("/structures")
def list_salary_structures(
    employee_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_permissions("payroll:read")),
    db: Session = Depends(get_db),
):
    q = db.query(SalaryStructure).filter(SalaryStructure.tenant_id == ctx.tenant_id, SalaryStructure.is_active.is_(True))
    if not ctx.has_permission("payroll:process"):
        if ctx.employee:
            q = q.filter(SalaryStructure.employee_id == ctx.employee.id)
        else:
            return []
    elif employee_id:
        q = q.filter(SalaryStructure.employee_id == employee_id)

    rows = q.order_by(SalaryStructure.effective_from.desc()).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name} ({e.employee_code})" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": s.id,
            "employee_id": s.employee_id,
            "employee_label": emp_map.get(s.employee_id, ""),
            "name": s.name,
            "effective_from": s.effective_from,
            "ctc_annual": float(s.ctc_annual),
            "basic_monthly": float(s.basic_monthly),
            "hra_monthly": float(s.hra_monthly),
            "da_monthly": float(s.da_monthly),
            "conveyance_monthly": float(s.conveyance_monthly),
            "special_allowance_monthly": float(s.special_allowance_monthly),
            "pf_applicable": s.pf_applicable,
            "esi_applicable": s.esi_applicable,
            "pt_applicable": s.pt_applicable,
        }
        for s in rows
    ]


@router.post("/structures", status_code=status.HTTP_201_CREATED)
def create_salary_structure(
    payload: SalaryStructureCreate,
    ctx: CurrentContext = Depends(require_permissions("payroll:process")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id, Employee.tenant_id == ctx.tenant_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    db.query(SalaryStructure).filter(
        SalaryStructure.tenant_id == ctx.tenant_id, SalaryStructure.employee_id == payload.employee_id, SalaryStructure.is_active.is_(True)
    ).update({"is_active": False})
    s = SalaryStructure(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(s)
    log_audit(db, ctx.tenant_id, "SALARY_STRUCTURE_UPDATED", "salary_structure", emp.id, ctx.user.id, ctx.user.email)
    db.commit()
    db.refresh(s)
    return s


@router.get("/statutory-rules")
def list_statutory_rules(ctx: CurrentContext = Depends(require_permissions("payroll:read")), db: Session = Depends(get_db)):
    return (
        db.query(PayrollStatutoryRule)
        .filter(PayrollStatutoryRule.tenant_id == ctx.tenant_id)
        .order_by(PayrollStatutoryRule.rule_type.asc(), PayrollStatutoryRule.effective_from.desc())
        .all()
    )


@router.post("/statutory-rules", status_code=status.HTTP_201_CREATED)
def create_statutory_rule(
    payload: StatutoryRulePayload,
    ctx: CurrentContext = Depends(require_permissions("payroll:process")),
    db: Session = Depends(get_db),
):
    rule = PayrollStatutoryRule(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(rule)
    log_audit(db, ctx.tenant_id, "STATUTORY_RULE_CREATED", "payroll_statutory_rule", rule.id, ctx.user.id, ctx.user.email, metadata={"rule_type": rule.rule_type, "state": rule.state})
    db.commit()
    db.refresh(rule)
    return rule


@router.put("/statutory-rules/{rule_id}")
def update_statutory_rule(
    rule_id: str,
    payload: StatutoryRulePayload,
    ctx: CurrentContext = Depends(require_permissions("payroll:process")),
    db: Session = Depends(get_db),
):
    rule = db.query(PayrollStatutoryRule).filter(PayrollStatutoryRule.id == rule_id, PayrollStatutoryRule.tenant_id == ctx.tenant_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Statutory rule not found")
    for k, v in payload.model_dump().items():
        setattr(rule, k, v)
    log_audit(db, ctx.tenant_id, "STATUTORY_RULE_UPDATED", "payroll_statutory_rule", rule.id, ctx.user.id, ctx.user.email)
    db.commit()
    return rule


@router.get("/loans")
def list_loans(ctx: CurrentContext = Depends(require_permissions("payroll:read")), db: Session = Depends(get_db)):
    q = db.query(EmployeeLoan).filter(EmployeeLoan.tenant_id == ctx.tenant_id)
    if not ctx.has_permission("payroll:process") and ctx.employee:
        q = q.filter(EmployeeLoan.employee_id == ctx.employee.id)
    return q.all()


@router.post("/loans", status_code=status.HTTP_201_CREATED)
def create_loan(payload: LoanCreatePayload, ctx: CurrentContext = Depends(require_permissions("payroll:process")), db: Session = Depends(get_db)):
    ln = EmployeeLoan(
        tenant_id=ctx.tenant_id,
        employee_id=payload.employee_id,
        loan_type=payload.loan_type,
        principal_amount=payload.principal_amount,
        monthly_emi=payload.monthly_emi,
        remaining_balance=payload.principal_amount,
        disbursed_on=payload.disbursed_on,
    )
    db.add(ln)
    db.commit()
    db.refresh(ln)
    return ln


@router.get("/runs")
def list_payroll_runs(ctx: CurrentContext = Depends(require_permissions("payroll:process")), db: Session = Depends(get_db)):
    return (
        db.query(PayrollRun)
        .filter(PayrollRun.tenant_id == ctx.tenant_id)
        .order_by(PayrollRun.year.desc(), PayrollRun.month.desc())
        .all()
    )


@router.post("/runs/preview")
def preview_payroll_run(
    payload: PayrollPreviewRequest,
    ctx: CurrentContext = Depends(require_permissions("payroll:process")),
    db: Session = Depends(get_db),
):
    try:
        run = run_payroll_preview(
            db=db,
            tenant_id=ctx.tenant_id,
            month=payload.month,
            year=payload.year,
            actor_user_id=ctx.user.id,
            employee_adjustments=payload.employee_adjustments,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    log_audit(db, ctx.tenant_id, "PAYROLL_PREVIEW_RUN", "payroll_run", run.id, ctx.user.id, ctx.user.email, metadata={"month": payload.month, "year": payload.year})
    db.commit()
    return get_payroll_run(run.id, ctx, db)


@router.get("/runs/{run_id}")
def get_payroll_run(run_id: str, ctx: CurrentContext = Depends(require_permissions("payroll:process")), db: Session = Depends(get_db)):
    run = db.query(PayrollRun).filter(PayrollRun.id == run_id, PayrollRun.tenant_id == ctx.tenant_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    recs = db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id).all()
    emp_map = {e.id: e for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return {
        "run": run,
        "records": [
            {
                "id": r.id,
                "employee_id": r.employee_id,
                "employee_code": emp_map[r.employee_id].employee_code if r.employee_id in emp_map else "",
                "employee_name": f"{emp_map[r.employee_id].first_name} {emp_map[r.employee_id].last_name}" if r.employee_id in emp_map else "",
                "calendar_days": r.calendar_days,
                "paid_days": float(r.paid_days),
                "lop_days": float(r.lop_days),
                "overtime_hours": float(r.overtime_hours),
                "earnings": r.earnings_json,
                "deductions": r.deductions_json,
                "employer_contributions": r.employer_contributions_json,
                "gross_pay": float(r.gross_pay),
                "total_deductions": float(r.total_deductions),
                "net_pay": float(r.net_pay),
                "is_on_hold": r.is_on_hold,
                "hold_reason": r.hold_reason,
            }
            for r in recs
        ],
    }


@router.patch("/records/{record_id}/hold")
def toggle_salary_hold(
    record_id: str,
    payload: HoldRecordRequest,
    ctx: CurrentContext = Depends(require_permissions("payroll:approve")),
    db: Session = Depends(get_db),
):
    rec = db.query(PayrollRecord).filter(PayrollRecord.id == record_id, PayrollRecord.tenant_id == ctx.tenant_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    rec.is_on_hold = payload.is_on_hold
    rec.hold_reason = payload.hold_reason
    run = db.query(PayrollRun).filter(PayrollRun.id == rec.payroll_run_id).first()
    if run:
        all_recs = db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id, PayrollRecord.is_on_hold.is_(False)).all()
        run.total_gross = round(sum(float(x.gross_pay) for x in all_recs), 2)
        run.total_deductions = round(sum(float(x.total_deductions) for x in all_recs), 2)
        run.total_net = round(sum(float(x.net_pay) for x in all_recs), 2)
    log_audit(db, ctx.tenant_id, "PAYROLL_HOLD_TOGGLED", "payroll_record", rec.id, ctx.user.id, ctx.user.email)
    db.commit()
    return rec


@router.post("/runs/{run_id}/approve")
def approve_and_finalize_payroll(
    run_id: str,
    ctx: CurrentContext = Depends(require_permissions("payroll:approve")),
    db: Session = Depends(get_db),
):
    run = db.query(PayrollRun).filter(PayrollRun.id == run_id, PayrollRun.tenant_id == ctx.tenant_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    if run.status == "PAID":
        return {"message": "Payroll already finalized", "run": run}

    finalize_payroll_run(db, ctx.tenant_id, run, ctx.user.id)

    recs = db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id, PayrollRecord.is_on_hold.is_(False)).all()
    for r in recs:
        emp = db.query(Employee).filter(Employee.id == r.employee_id).first()
        if emp and emp.user_id:
            send_notification_sync(
                db,
                ctx.tenant_id,
                emp.user_id,
                "Payslip Available",
                f"Your salary payslip for {run.month:02d}/{run.year} (Net INR {float(r.net_pay):,.2f}) is now ready.",
                category="PAYROLL",
                link="/payroll",
            )

    log_audit(db, ctx.tenant_id, "PAYROLL_FINALIZED", "payroll_run", run.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Payroll approved and payslips generated", "run": run}


@router.get("/runs/{run_id}/bank-statement")
def download_bank_statement(run_id: str, ctx: CurrentContext = Depends(require_permissions("payroll:approve")), db: Session = Depends(get_db)):
    run = db.query(PayrollRun).filter(PayrollRun.id == run_id, PayrollRun.tenant_id == ctx.tenant_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    recs = db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id, PayrollRecord.is_on_hold.is_(False)).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Employee Code", "Beneficiary Name", "Bank Name", "Account Number", "IFSC", "Payment Mode", "Net Amount (INR)", "Narration"])
    for r in recs:
        emp = db.query(Employee).filter(Employee.id == r.employee_id).first()
        bank = db.query(EmployeeBankDetail).filter(EmployeeBankDetail.employee_id == r.employee_id).first()
        acc = decrypt_pii(bank.account_number_enc) if bank else "PENDING"
        ifsc = decrypt_pii(bank.ifsc_code_enc) if bank else "PENDING"
        writer.writerow([
            emp.employee_code if emp else "",
            bank.account_holder_name if bank else (f"{emp.first_name} {emp.last_name}" if emp else ""),
            bank.bank_name if bank else "",
            acc,
            ifsc,
            bank.payment_mode if bank else "NEFT",
            f"{float(r.net_pay):.2f}",
            f"SALARY {run.month:02d}/{run.year}",
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ydm_bank_transfer_{run.year}_{run.month:02d}.csv"},
    )


@router.get("/payslips")
def list_payslips(ctx: CurrentContext = Depends(require_permissions("payroll:read")), db: Session = Depends(get_db)):
    q = db.query(Payslip).filter(Payslip.tenant_id == ctx.tenant_id)
    if not ctx.has_permission("payroll:process") and not ctx.has_permission("payroll:approve"):
        if not ctx.employee:
            return []
        q = q.filter(Payslip.employee_id == ctx.employee.id)

    slips = q.order_by(Payslip.year.desc(), Payslip.month.desc()).all()
    emp_map = {e.id: e for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    rec_map = {r.id: r for r in db.query(PayrollRecord).filter(PayrollRecord.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": s.id,
            "payslip_number": s.payslip_number,
            "employee_id": s.employee_id,
            "employee_name": f"{emp_map[s.employee_id].first_name} {emp_map[s.employee_id].last_name}" if s.employee_id in emp_map else "",
            "employee_code": emp_map[s.employee_id].employee_code if s.employee_id in emp_map else "",
            "month": s.month,
            "year": s.year,
            "gross_pay": float(rec_map[s.payroll_record_id].gross_pay) if s.payroll_record_id in rec_map else 0.0,
            "total_deductions": float(rec_map[s.payroll_record_id].total_deductions) if s.payroll_record_id in rec_map else 0.0,
            "net_pay": float(rec_map[s.payroll_record_id].net_pay) if s.payroll_record_id in rec_map else 0.0,
            "earnings": rec_map[s.payroll_record_id].earnings_json if s.payroll_record_id in rec_map else {},
            "deductions": rec_map[s.payroll_record_id].deductions_json if s.payroll_record_id in rec_map else {},
            "generated_at": s.generated_at,
        }
        for s in slips
    ]


@router.get("/payslips/{payslip_id}/pdf")
def download_payslip_pdf(payslip_id: str, ctx: CurrentContext = Depends(require_permissions("payroll:read")), db: Session = Depends(get_db)):
    slip = db.query(Payslip).filter(Payslip.id == payslip_id, Payslip.tenant_id == ctx.tenant_id).first()
    if not slip:
        raise HTTPException(status_code=404, detail="Payslip not found")
    if not ctx.has_permission("payroll:process") and not ctx.has_permission("payroll:approve"):
        if not ctx.employee or slip.employee_id != ctx.employee.id:
            raise HTTPException(status_code=403, detail="Unauthorized payslip access")

    try:
        pdf_bytes = storage_service.read_bytes(ctx.tenant_id, slip.pdf_key) if slip.pdf_key else None
    except HTTPException:
        pdf_bytes = None

    if not pdf_bytes:
        org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
        emp = db.query(Employee).filter(Employee.id == slip.employee_id).first()
        rec = db.query(PayrollRecord).filter(PayrollRecord.id == slip.payroll_record_id).first()
        pdf_bytes = generate_payslip_pdf(org, emp, rec, slip.month, slip.year)

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={slip.payslip_number}.pdf"},
    )


@router.get("/fnf")
def list_fnf_settlements(ctx: CurrentContext = Depends(require_permissions("payroll:process")), db: Session = Depends(get_db)):
    rows = db.query(FullAndFinalSettlement).filter(FullAndFinalSettlement.tenant_id == ctx.tenant_id).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name} ({e.employee_code})" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": f.id,
            "employee_id": f.employee_id,
            "employee_label": emp_map.get(f.employee_id, ""),
            "last_working_date": f.last_working_date,
            "pending_salary": float(f.pending_salary),
            "leave_encashment": float(f.leave_encashment),
            "gratuity_amount": float(f.gratuity_amount),
            "deductions_and_recoveries": float(f.deductions_and_recoveries),
            "net_settlement": float(f.net_settlement),
            "status": f.status,
        }
        for f in rows
    ]


@router.post("/fnf", status_code=status.HTTP_201_CREATED)
def calculate_fnf(payload: FnfRequest, ctx: CurrentContext = Depends(require_permissions("payroll:approve")), db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id, Employee.tenant_id == ctx.tenant_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    fnf = compute_fnf_settlement(db, ctx.tenant_id, emp, payload.last_working_date, payload.deductions_and_recoveries)
    db.commit()
    db.refresh(fnf)
    return fnf
