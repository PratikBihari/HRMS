import calendar
import io
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.storage import storage_service
from app.models import (
    Attendance,
    Employee,
    EmployeeLoan,
    FullAndFinalSettlement,
    LeaveApplication,
    LeaveType,
    Organization,
    PayrollRecord,
    PayrollRun,
    PayrollStatutoryRule,
    Payslip,
    Reimbursement,
    SalaryStructure,
)


def _r(val: float | Decimal) -> float:
    return float(Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _get_active_rule(
    db: Session, tenant_id: str, rule_type: str, period_date: date, state: str = "ALL"
) -> Optional[dict]:
    rules = (
        db.query(PayrollStatutoryRule)
        .filter(
            PayrollStatutoryRule.tenant_id == tenant_id,
            PayrollStatutoryRule.rule_type == rule_type,
            PayrollStatutoryRule.is_active.is_(True),
            PayrollStatutoryRule.effective_from <= period_date,
        )
        .order_by(PayrollStatutoryRule.effective_from.desc())
        .all()
    )
    for r in rules:
        if r.effective_to and r.effective_to < period_date:
            continue
        if r.state.lower() == state.lower():
            return r.config_json
    for r in rules:
        if r.effective_to and r.effective_to < period_date:
            continue
        if r.state == "ALL":
            return r.config_json
    return None


def compute_tds_monthly(annual_taxable_gross: float, regime_config: Optional[dict]) -> float:
    if not regime_config or annual_taxable_gross <= 0:
        return 0.0
    std_ded = float(regime_config.get("standard_deduction", 0))
    taxable = max(0.0, annual_taxable_gross - std_ded)
    rebate_limit = float(regime_config.get("rebate_87a_limit", 0))
    if taxable <= rebate_limit:
        return 0.0

    tax = 0.0
    prev_limit = 0.0
    for slab in regime_config.get("slabs", []):
        up_to = slab.get("up_to")
        rate = float(slab.get("rate", 0))
        if up_to is None:
            tax += max(0.0, taxable - prev_limit) * rate
            break
        upper = float(up_to)
        if taxable > prev_limit:
            taxable_in_slab = min(taxable, upper) - prev_limit
            tax += max(0.0, taxable_in_slab) * rate
        prev_limit = upper

    cess_rate = float(regime_config.get("cess_rate", 0.04))
    total_tax = tax * (1.0 + cess_rate)
    return _r(total_tax / 12.0)


def compute_pt(gross_earned: float, month: int, pt_config: Optional[dict]) -> float:
    if not pt_config or gross_earned <= 0:
        return 0.0
    for slab in pt_config.get("slabs", []):
        if float(slab["min"]) <= gross_earned <= float(slab["max"]):
            if month == 2 and "feb_tax" in slab:
                return _r(float(slab["feb_tax"]))
            return _r(float(slab["tax"]))
    return 0.0


def compute_employee_payroll_line(
    db: Session,
    tenant_id: str,
    employee: Employee,
    structure: SalaryStructure,
    month: int,
    year: int,
    lop_days: float = 0.0,
    overtime_hours: float = 0.0,
    bonus_amount: float = 0.0,
    arrears_amount: float = 0.0,
    reimbursement_amount: float = 0.0,
) -> Dict[str, Any]:
    cal_days = calendar.monthrange(year, month)[1]
    period_date = date(year, month, 1)
    paid_days = max(0.0, float(cal_days) - float(lop_days))
    prorate = paid_days / float(cal_days) if cal_days > 0 else 1.0

    basic_full = float(structure.basic_monthly)
    da_full = float(structure.da_monthly)
    basic_earned = _r(basic_full * prorate)
    hra_earned = _r(float(structure.hra_monthly) * prorate)
    da_earned = _r(da_full * prorate)
    conv_earned = _r(float(structure.conveyance_monthly) * prorate)
    special_earned = _r(float(structure.special_allowance_monthly) * prorate)

    other_earned = {}
    other_sum = 0.0
    for k, v in (structure.other_allowances_json or {}).items():
        amt = _r(float(v) * prorate)
        other_earned[k] = amt
        other_sum += amt

    base_monthly = basic_full + da_full + float(structure.hra_monthly) + float(structure.conveyance_monthly) + float(structure.special_allowance_monthly)
    hourly_rate = (base_monthly / (cal_days * 8.0)) if cal_days > 0 else 0.0
    overtime_pay = _r(float(overtime_hours) * hourly_rate * 2.0)

    earnings: Dict[str, float] = {
        "Basic Salary": basic_earned,
        "HRA": hra_earned,
    }
    if da_earned > 0:
        earnings["Dearness Allowance"] = da_earned
    if conv_earned > 0:
        earnings["Conveyance Allowance"] = conv_earned
    if special_earned > 0:
        earnings["Special Allowance"] = special_earned
    for k, v in other_earned.items():
        if v > 0:
            earnings[k] = v
    if overtime_pay > 0:
        earnings["Overtime Pay"] = overtime_pay
    if bonus_amount > 0:
        earnings["Bonus"] = _r(bonus_amount)
    if arrears_amount > 0:
        earnings["Salary Arrears"] = _r(arrears_amount)
    if reimbursement_amount > 0:
        earnings["Reimbursements"] = _r(reimbursement_amount)

    gross_pay = _r(sum(earnings.values()))
    statutory_gross = gross_pay - _r(reimbursement_amount)

    # Statutory calculations from DB rules
    pf_rule = _get_active_rule(db, tenant_id, "PF", period_date)
    esi_rule = _get_active_rule(db, tenant_id, "ESI", period_date)
    pt_rule = _get_active_rule(db, tenant_id, "PT", period_date, state=employee.work_state or "Maharashtra")
    tds_rule_type = "TDS_OLD" if employee.tax_regime == "OLD" else "TDS_NEW"
    tds_rule = _get_active_rule(db, tenant_id, tds_rule_type, period_date)

    deductions: Dict[str, float] = {}
    employer_contrib: Dict[str, float] = {}

    if structure.pf_applicable and pf_rule:
        pf_wage = basic_earned + da_earned
        if pf_rule.get("cap_at_ceiling", True):
            pf_wage = min(pf_wage, float(pf_rule.get("wage_ceiling", 15000)))
        epf_ee = _r(pf_wage * float(pf_rule.get("employee_rate", 0.12)))
        epf_er = _r(pf_wage * float(pf_rule.get("employer_epf_rate", 0.0367)))
        eps_er = _r(pf_wage * float(pf_rule.get("employer_eps_rate", 0.0833)))
        if epf_ee > 0:
            deductions["Provident Fund (EPF)"] = epf_ee
        employer_contrib["Employer EPF"] = epf_er
        employer_contrib["Employer EPS"] = eps_er

    if structure.esi_applicable and esi_rule:
        esi_ceiling = float(esi_rule.get("gross_ceiling", 21000))
        if 0 < statutory_gross <= esi_ceiling:
            esi_ee = _r(statutory_gross * float(esi_rule.get("employee_rate", 0.0075)))
            esi_er = _r(statutory_gross * float(esi_rule.get("employer_rate", 0.0325)))
            deductions["ESI"] = esi_ee
            employer_contrib["Employer ESI"] = esi_er

    if structure.pt_applicable and pt_rule:
        pt_amt = compute_pt(statutory_gross, month, pt_rule)
        if pt_amt > 0:
            deductions["Professional Tax"] = pt_amt

    # Annualize statutory gross for TDS estimation
    annual_proj = statutory_gross * 12.0
    tds_amt = compute_tds_monthly(annual_proj, tds_rule)
    if tds_amt > 0:
        deductions["Income Tax (TDS)"] = tds_amt

    # Active Loans / Advances
    active_loans = (
        db.query(EmployeeLoan)
        .filter(
            EmployeeLoan.tenant_id == tenant_id,
            EmployeeLoan.employee_id == employee.id,
            EmployeeLoan.status == "ACTIVE",
            EmployeeLoan.remaining_balance > 0,
        )
        .all()
    )
    loan_deduction = 0.0
    for ln in active_loans:
        emi = min(float(ln.monthly_emi), float(ln.remaining_balance))
        loan_deduction += emi
    if loan_deduction > 0:
        deductions["Loan / Advance EMI"] = _r(loan_deduction)

    total_deductions = _r(sum(deductions.values()))
    net_pay = _r(max(0.0, gross_pay - total_deductions))

    return {
        "calendar_days": cal_days,
        "paid_days": _r(paid_days),
        "lop_days": _r(lop_days),
        "overtime_hours": _r(overtime_hours),
        "earnings": earnings,
        "deductions": deductions,
        "employer_contributions": employer_contrib,
        "gross_pay": gross_pay,
        "total_deductions": total_deductions,
        "net_pay": net_pay,
    }


def run_payroll_preview(
    db: Session,
    tenant_id: str,
    month: int,
    year: int,
    actor_user_id: str,
    employee_adjustments: Optional[Dict[str, dict]] = None,
) -> PayrollRun:
    cal_days = calendar.monthrange(year, month)[1]
    start_dt = date(year, month, 1)
    end_dt = date(year, month, cal_days)

    run = (
        db.query(PayrollRun)
        .filter(PayrollRun.tenant_id == tenant_id, PayrollRun.month == month, PayrollRun.year == year)
        .first()
    )
    if run and run.status == "PAID":
        raise ValueError("Payroll for this month is already PAID and locked.")
    if not run:
        run = PayrollRun(tenant_id=tenant_id, month=month, year=year, status="PREVIEW", processed_by=actor_user_id)
        db.add(run)
        db.flush()
    else:
        db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id).delete()
        run.status = "PREVIEW"
        run.processed_by = actor_user_id

    employees = (
        db.query(Employee)
        .filter(Employee.tenant_id == tenant_id, Employee.status == "ACTIVE", Employee.deleted_at.is_(None))
        .all()
    )

    lwp_type = (
        db.query(LeaveType).filter(LeaveType.tenant_id == tenant_id, LeaveType.code == "LWP").first()
    )

    total_gross = 0.0
    total_ded = 0.0
    total_net = 0.0
    count = 0

    for emp in employees:
        structure = (
            db.query(SalaryStructure)
            .filter(
                SalaryStructure.tenant_id == tenant_id,
                SalaryStructure.employee_id == emp.id,
                SalaryStructure.is_active.is_(True),
            )
            .order_by(SalaryStructure.effective_from.desc())
            .first()
        )
        if not structure:
            continue

        # Gather attendance LOP & OT
        att_rows = (
            db.query(Attendance)
            .filter(
                Attendance.tenant_id == tenant_id,
                Attendance.employee_id == emp.id,
                Attendance.date >= start_dt,
                Attendance.date <= end_dt,
            )
            .all()
        )
        ot_mins = sum(a.overtime_minutes for a in att_rows)
        lop_att = sum(1.0 for a in att_rows if a.status in ("ABSENT", "LOP")) + sum(
            0.5 for a in att_rows if a.status == "HALF_DAY"
        )

        lop_leaves = 0.0
        if lwp_type:
            lwp_apps = (
                db.query(LeaveApplication)
                .filter(
                    LeaveApplication.tenant_id == tenant_id,
                    LeaveApplication.employee_id == emp.id,
                    LeaveApplication.leave_type_id == lwp_type.id,
                    LeaveApplication.status == "APPROVED",
                    LeaveApplication.start_date >= start_dt,
                    LeaveApplication.end_date <= end_dt,
                )
                .all()
            )
            lop_leaves = sum(float(la.days_count) for la in lwp_apps)

        approved_reimb = (
            db.query(Reimbursement)
            .filter(
                Reimbursement.tenant_id == tenant_id,
                Reimbursement.employee_id == emp.id,
                Reimbursement.status == "APPROVED",
            )
            .all()
        )
        reimb_total = sum(float(r.amount_inr) for r in approved_reimb)

        adj = (employee_adjustments or {}).get(emp.id, {})
        lop_days = float(adj.get("lop_days", max(lop_att, lop_leaves)))
        ot_hours = float(adj.get("overtime_hours", round(ot_mins / 60.0, 2)))
        bonus = float(adj.get("bonus_amount", 0.0))
        arrears = float(adj.get("arrears_amount", 0.0))

        calc = compute_employee_payroll_line(
            db=db,
            tenant_id=tenant_id,
            employee=emp,
            structure=structure,
            month=month,
            year=year,
            lop_days=lop_days,
            overtime_hours=ot_hours,
            bonus_amount=bonus,
            arrears_amount=arrears,
            reimbursement_amount=reimb_total,
        )

        rec = PayrollRecord(
            tenant_id=tenant_id,
            payroll_run_id=run.id,
            employee_id=emp.id,
            calendar_days=calc["calendar_days"],
            paid_days=calc["paid_days"],
            lop_days=calc["lop_days"],
            overtime_hours=calc["overtime_hours"],
            earnings_json=calc["earnings"],
            deductions_json=calc["deductions"],
            employer_contributions_json=calc["employer_contributions"],
            bonus_amount=bonus,
            arrears_amount=arrears,
            reimbursement_amount=reimb_total,
            gross_pay=calc["gross_pay"],
            total_deductions=calc["total_deductions"],
            net_pay=calc["net_pay"],
            is_on_hold=bool(adj.get("is_on_hold", False)),
            hold_reason=adj.get("hold_reason"),
        )
        db.add(rec)
        count += 1
        if not rec.is_on_hold:
            total_gross += calc["gross_pay"]
            total_ded += calc["total_deductions"]
            total_net += calc["net_pay"]

    run.total_employees = count
    run.total_gross = _r(total_gross)
    run.total_deductions = _r(total_ded)
    run.total_net = _r(total_net)
    db.flush()
    return run


def generate_payslip_pdf(
    org: Optional[Organization],
    emp: Employee,
    record: PayrollRecord,
    month: int,
    year: int,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    elements: List[Any] = []

    company_name = org.legal_name if org else "YDM Technologies Pvt Ltd"
    month_name = calendar.month_name[month]

    elements.append(Paragraph(f"<b>{company_name}</b>", styles["Title"]))
    elements.append(Paragraph(f"Salary Payslip for {month_name} {year}", styles["Heading2"]))
    elements.append(Spacer(1, 6))

    meta_data = [
        ["Employee Name", f"{emp.first_name} {emp.last_name}", "Employee Code", emp.employee_code],
        ["Work Email", emp.work_email, "Date of Joining", str(emp.date_of_joining)],
        ["Paid Days", f"{record.paid_days} / {record.calendar_days}", "LOP Days", str(record.lop_days)],
        ["UAN", emp.uan_number or "N/A", "Tax Regime", emp.tax_regime],
    ]
    meta_table = Table(meta_data, colWidths=[38 * mm, 52 * mm, 38 * mm, 46 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 12))

    earn_items = list((record.earnings_json or {}).items())
    ded_items = list((record.deductions_json or {}).items())
    max_rows = max(len(earn_items), len(ded_items), 1)
    rows = [["Earnings", "Amount (INR)", "Deductions", "Amount (INR)"]]
    for i in range(max_rows):
        ek, ev = earn_items[i] if i < len(earn_items) else ("", "")
        dk, dv = ded_items[i] if i < len(ded_items) else ("", "")
        rows.append(
            [
                ek,
                f"INR {ev:,.2f}" if isinstance(ev, (int, float)) else "",
                dk,
                f"INR {dv:,.2f}" if isinstance(dv, (int, float)) else "",
            ]
        )
    rows.append(
        [
            "Gross Earnings",
            f"INR {float(record.gross_pay):,.2f}",
            "Total Deductions",
            f"INR {float(record.total_deductions):,.2f}",
        ]
    )

    pay_table = Table(rows, colWidths=[52 * mm, 35 * mm, 52 * mm, 35 * mm])
    pay_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EEF2FF")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("ALIGN", (3, 1), (3, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(pay_table)
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"<b>Net Payable: INR {float(record.net_pay):,.2f}</b>", styles["Heading2"]))
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph("This is a system-generated payslip from YDM HRMS (Asia/Kolkata). Signature not required.", styles["Normal"])
    )

    doc.build(elements)
    return buf.getvalue()


def finalize_payroll_run(db: Session, tenant_id: str, run: PayrollRun, approver_user_id: str) -> PayrollRun:
    org = db.query(Organization).filter(Organization.tenant_id == tenant_id).first()
    records = db.query(PayrollRecord).filter(PayrollRecord.payroll_run_id == run.id).all()

    now = datetime.now(timezone.utc)
    for rec in records:
        if rec.is_on_hold:
            continue
        emp = db.query(Employee).filter(Employee.id == rec.employee_id).first()
        if not emp:
            continue

        # Deduct loan EMI balances
        emi_ded = float((rec.deductions_json or {}).get("Loan / Advance EMI", 0.0))
        if emi_ded > 0:
            loans = (
                db.query(EmployeeLoan)
                .filter(
                    EmployeeLoan.tenant_id == tenant_id,
                    EmployeeLoan.employee_id == emp.id,
                    EmployeeLoan.status == "ACTIVE",
                )
                .all()
            )
            rem_to_apply = emi_ded
            for ln in loans:
                if rem_to_apply <= 0:
                    break
                take = min(float(ln.monthly_emi), float(ln.remaining_balance), rem_to_apply)
                ln.remaining_balance = _r(float(ln.remaining_balance) - take)
                rem_to_apply -= take
                if ln.remaining_balance <= 0:
                    ln.status = "CLOSED"

        # Mark approved reimbursements as PAID
        db.query(Reimbursement).filter(
            Reimbursement.tenant_id == tenant_id,
            Reimbursement.employee_id == emp.id,
            Reimbursement.status == "APPROVED",
        ).update({"status": "PAID", "payment_reference": f"PAY-{run.year}{run.month:02d}"})

        existing_slip = db.query(Payslip).filter(Payslip.payroll_record_id == rec.id).first()
        if not existing_slip:
            pdf_bytes = generate_payslip_pdf(org, emp, rec, run.month, run.year)
            pdf_key, _, _ = storage_service.save_bytes(
                tenant_id,
                "payslips",
                f"payslip_{emp.employee_code}_{run.year}_{run.month:02d}.pdf",
                pdf_bytes,
                "application/pdf",
            )
            db.add(
                Payslip(
                    tenant_id=tenant_id,
                    payroll_record_id=rec.id,
                    employee_id=emp.id,
                    month=run.month,
                    year=run.year,
                    payslip_number=f"PS-{run.year}{run.month:02d}-{emp.employee_code}",
                    pdf_key=pdf_key,
                    generated_at=now,
                )
            )

    run.status = "PAID"
    run.approved_by = approver_user_id
    run.approved_at = now
    db.flush()
    return run


def compute_fnf_settlement(
    db: Session,
    tenant_id: str,
    employee: Employee,
    last_working_date: date,
    deductions_and_recoveries: float = 0.0,
) -> FullAndFinalSettlement:
    structure = (
        db.query(SalaryStructure)
        .filter(SalaryStructure.tenant_id == tenant_id, SalaryStructure.employee_id == employee.id, SalaryStructure.is_active.is_(True))
        .order_by(SalaryStructure.effective_from.desc())
        .first()
    )
    basic_monthly = float(structure.basic_monthly) if structure else 0.0
    da_monthly = float(structure.da_monthly) if structure else 0.0
    gross_monthly = (
        float(structure.basic_monthly)
        + float(structure.hra_monthly)
        + float(structure.da_monthly)
        + float(structure.conveyance_monthly)
        + float(structure.special_allowance_monthly)
        if structure
        else 0.0
    )

    cal_days = calendar.monthrange(last_working_date.year, last_working_date.month)[1]
    pending_salary = _r((gross_monthly / cal_days) * last_working_date.day) if cal_days else 0.0

    # Gratuity via configurable rule
    grat_rule = _get_active_rule(db, tenant_id, "GRATUITY", last_working_date) or {
        "min_years_service": 5,
        "days_factor": 15,
        "month_working_days": 26,
    }
    service_years = (last_working_date - employee.date_of_joining).days / 365.25
    gratuity = 0.0
    if service_years >= float(grat_rule.get("min_years_service", 5)):
        completed_years = round(service_years)
        gratuity = _r(
            (basic_monthly + da_monthly)
            * float(grat_rule.get("days_factor", 15))
            / float(grat_rule.get("month_working_days", 26))
            * completed_years
        )

    # Leave encashment on EL/PL
    leave_encash = _r((basic_monthly / 26.0) * 5.0)
    net = _r(max(0.0, pending_salary + leave_encash + gratuity - deductions_and_recoveries))

    fnf = db.query(FullAndFinalSettlement).filter(FullAndFinalSettlement.employee_id == employee.id).first()
    if not fnf:
        fnf = FullAndFinalSettlement(
            tenant_id=tenant_id,
            employee_id=employee.id,
            last_working_date=last_working_date,
            pending_salary=pending_salary,
            leave_encashment=leave_encash,
            gratuity_amount=gratuity,
            deductions_and_recoveries=_r(deductions_and_recoveries),
            net_settlement=net,
            status="DRAFT",
            breakdown_json={"service_years": round(service_years, 2), "gross_monthly": gross_monthly},
        )
        db.add(fnf)
    else:
        fnf.last_working_date = last_working_date
        fnf.pending_salary = pending_salary
        fnf.leave_encashment = leave_encash
        fnf.gratuity_amount = gratuity
        fnf.deductions_and_recoveries = _r(deductions_and_recoveries)
        fnf.net_settlement = net
    db.flush()
    return fnf
