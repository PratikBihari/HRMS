from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, TenantMixin, TimestampMixin, new_uuid


class SalaryComponent(Base, TenantMixin, TimestampMixin):
    __tablename__ = "salary_components"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    component_type: Mapped[str] = mapped_column(String(24), nullable=False)  # EARNING, DEDUCTION, EMPLOYER
    calc_type: Mapped[str] = mapped_column(String(24), default="FIXED", nullable=False)  # FIXED, PCT_OF_CTC, PCT_OF_BASIC
    default_value: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    is_taxable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_pf_applicable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_esi_applicable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_sal_comp_code"),)


class SalaryStructure(Base, TenantMixin, TimestampMixin):
    __tablename__ = "salary_structures"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    ctc_annual: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    basic_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    hra_monthly: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    da_monthly: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    conveyance_monthly: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    special_allowance_monthly: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    other_allowances_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    pf_applicable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    esi_applicable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pt_applicable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PayrollStatutoryRule(Base, TenantMixin, TimestampMixin):
    """Effective-dated statutory tax slabs & PF/ESI/PT/Gratuity rules — never hardcoded in logic."""

    __tablename__ = "payroll_statutory_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    rule_type: Mapped[str] = mapped_column(String(40), nullable=False)  # PF, ESI, PT, TDS_NEW, TDS_OLD, GRATUITY
    state: Mapped[str] = mapped_column(String(60), default="ALL", nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    config_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class EmployeeLoan(Base, TenantMixin, TimestampMixin):
    __tablename__ = "employee_loans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    loan_type: Mapped[str] = mapped_column(String(40), default="SALARY_ADVANCE", nullable=False)
    principal_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    monthly_emi: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    remaining_balance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)  # ACTIVE, CLOSED
    disbursed_on: Mapped[date] = mapped_column(Date, nullable=False)


class PayrollRun(Base, TenantMixin, TimestampMixin):
    __tablename__ = "payroll_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)  # DRAFT, PREVIEW, APPROVED, PAID
    total_employees: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_gross: Mapped[float] = mapped_column(Numeric(14, 2), default=0.0, nullable=False)
    total_deductions: Mapped[float] = mapped_column(Numeric(14, 2), default=0.0, nullable=False)
    total_net: Mapped[float] = mapped_column(Numeric(14, 2), default=0.0, nullable=False)
    processed_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    approved_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("tenant_id", "month", "year", name="uq_payroll_run_month"),)


class PayrollRecord(Base, TenantMixin, TimestampMixin):
    __tablename__ = "payroll_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    payroll_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("payroll_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calendar_days: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_days: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    lop_days: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False)
    overtime_hours: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    earnings_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    deductions_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    employer_contributions_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    bonus_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    arrears_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    reimbursement_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    gross_pay: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    total_deductions: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    net_pay: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    is_on_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hold_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    __table_args__ = (UniqueConstraint("payroll_run_id", "employee_id", name="uq_payroll_rec_emp"),)


class Payslip(Base, TenantMixin, TimestampMixin):
    __tablename__ = "payslips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    payroll_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("payroll_records.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    payslip_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    pdf_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FullAndFinalSettlement(Base, TenantMixin, TimestampMixin):
    __tablename__ = "full_and_final_settlements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    last_working_date: Mapped[date] = mapped_column(Date, nullable=False)
    pending_salary: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    leave_encashment: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    gratuity_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    deductions_and_recoveries: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    net_settlement: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)  # DRAFT, APPROVED, SETTLED
    breakdown_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
