from datetime import date, time, timedelta
from typing import Dict

from sqlalchemy.orm import Session

from app.core.rbac import DEFAULT_ROLE_DEFINITIONS, PERMISSION_CATALOG
from app.models import (
    Holiday,
    LeavePolicy,
    LeaveType,
    PayrollStatutoryRule,
    Permission,
    Role,
    RolePermission,
    SalaryComponent,
    Shift,
    Subscription,
    SystemSetting,
    WorkflowRule,
)


def ensure_permissions_catalog(db: Session) -> Dict[str, Permission]:
    existing = {p.code: p for p in db.query(Permission).all()}
    for code, module, desc in PERMISSION_CATALOG:
        if code not in existing:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            db.flush()
            existing[code] = perm
    return existing


def bootstrap_tenant_defaults(db: Session, tenant_id: str) -> Dict[str, Role]:
    """Seeds default RBAC roles, Indian statutory payroll rules, leave types, shifts, and workflows for a tenant."""
    perm_map = ensure_permissions_catalog(db)

    roles_by_name: Dict[str, Role] = {}
    for role_name, cfg in DEFAULT_ROLE_DEFINITIONS.items():
        role = db.query(Role).filter(Role.tenant_id == tenant_id, Role.name == role_name).first()
        if not role:
            role = Role(
                tenant_id=tenant_id,
                name=role_name,
                description=cfg["description"],
                data_scope=cfg["data_scope"],
                is_system=cfg["is_system"],
            )
            db.add(role)
            db.flush()
            for pcode in cfg["permissions"]:
                perm = perm_map.get(pcode)
                if perm:
                    db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        roles_by_name[role_name] = role

    # Default Subscription
    if not db.query(Subscription).filter(Subscription.tenant_id == tenant_id).first():
        today = date.today()
        db.add(
            Subscription(
                tenant_id=tenant_id,
                plan_name="ENTERPRISE",
                billing_cycle="ANNUAL",
                seat_limit=500,
                price_per_seat_inr=199.00,
                status="ACTIVE",
                current_period_start=today,
                current_period_end=today + timedelta(days=365),
            )
        )

    # Default Shifts
    if not db.query(Shift).filter(Shift.tenant_id == tenant_id).first():
        db.add_all(
            [
                Shift(
                    tenant_id=tenant_id,
                    name="General Day Shift",
                    code="GEN",
                    start_time=time(9, 30),
                    end_time=time(18, 30),
                    grace_minutes=15,
                    break_minutes=60,
                    min_half_day_minutes=240,
                    min_full_day_minutes=480,
                    weekly_offs=[5, 6],
                ),
                Shift(
                    tenant_id=tenant_id,
                    name="Morning Shift",
                    code="MORN",
                    start_time=time(7, 0),
                    end_time=time(16, 0),
                    grace_minutes=10,
                    break_minutes=45,
                    is_rotational=True,
                    weekly_offs=[6],
                ),
                Shift(
                    tenant_id=tenant_id,
                    name="Night Support Shift",
                    code="NIGHT",
                    start_time=time(21, 30),
                    end_time=time(6, 30),
                    grace_minutes=15,
                    break_minutes=60,
                    is_night_shift=True,
                    is_rotational=True,
                    weekly_offs=[5, 6],
                ),
            ]
        )

    # Default Leave Types & Policies
    if not db.query(LeaveType).filter(LeaveType.tenant_id == tenant_id).first():
        leave_defs = [
            ("Casual Leave", "CL", True, 12.0, "MONTHLY", 0.0, False, False),
            ("Sick Leave", "SL", True, 12.0, "MONTHLY", 6.0, False, True),
            ("Earned Leave", "EL", True, 18.0, "MONTHLY", 30.0, True, False),
            ("Privilege Leave", "PL", True, 15.0, "ANNUAL", 30.0, True, False),
            ("Maternity Leave", "ML", True, 182.0, "ON_EVENT", 0.0, False, True),
            ("Paternity Leave", "PAT", True, 15.0, "ON_EVENT", 0.0, False, False),
            ("Compensatory Off", "COMP", True, 0.0, "EARNED", 0.0, False, False),
            ("Loss of Pay / Unpaid", "LWP", False, 365.0, "NONE", 0.0, False, False),
        ]
        for name, code, is_paid, quota, freq, cf, enc, doc in leave_defs:
            lt = LeaveType(
                tenant_id=tenant_id,
                name=name,
                code=code,
                is_paid=is_paid,
                annual_quota=quota,
                accrual_frequency=freq,
                max_carry_forward=cf,
                encashable=enc,
                requires_document=doc,
            )
            db.add(lt)
            db.flush()
            db.add(
                LeavePolicy(
                    tenant_id=tenant_id,
                    name=f"{name} Standard Policy",
                    leave_type_id=lt.id,
                    multi_level_approval=(code in {"EL", "PL", "ML"}),
                    encashment_max_days=15.0 if enc else 0.0,
                    rules_json={"probation_allowed": code in {"SL", "LWP"}},
                )
            )

    # Default Indian Holidays (current year)
    yr = date.today().year
    if not db.query(Holiday).filter(Holiday.tenant_id == tenant_id).first():
        db.add_all(
            [
                Holiday(tenant_id=tenant_id, name="Republic Day", date=date(yr, 1, 26), holiday_type="PUBLIC"),
                Holiday(tenant_id=tenant_id, name="Holi", date=date(yr, 3, 14), holiday_type="PUBLIC"),
                Holiday(tenant_id=tenant_id, name="Independence Day", date=date(yr, 8, 15), holiday_type="PUBLIC"),
                Holiday(tenant_id=tenant_id, name="Gandhi Jayanti", date=date(yr, 10, 2), holiday_type="PUBLIC"),
                Holiday(tenant_id=tenant_id, name="Diwali / Deepavali", date=date(yr, 10, 20), holiday_type="PUBLIC"),
                Holiday(tenant_id=tenant_id, name="Christmas Day", date=date(yr, 12, 25), holiday_type="PUBLIC"),
            ]
        )

    # Default Salary Components
    if not db.query(SalaryComponent).filter(SalaryComponent.tenant_id == tenant_id).first():
        db.add_all(
            [
                SalaryComponent(tenant_id=tenant_id, name="Basic Salary", code="BASIC", component_type="EARNING", calc_type="PCT_OF_CTC", default_value=40.0, is_pf_applicable=True),
                SalaryComponent(tenant_id=tenant_id, name="House Rent Allowance", code="HRA", component_type="EARNING", calc_type="PCT_OF_BASIC", default_value=50.0),
                SalaryComponent(tenant_id=tenant_id, name="Dearness Allowance", code="DA", component_type="EARNING", calc_type="FIXED", default_value=0.0, is_pf_applicable=True),
                SalaryComponent(tenant_id=tenant_id, name="Conveyance Allowance", code="CONV", component_type="EARNING", calc_type="FIXED", default_value=1600.0),
                SalaryComponent(tenant_id=tenant_id, name="Special Allowance", code="SPECIAL", component_type="EARNING", calc_type="FIXED", default_value=0.0),
                SalaryComponent(tenant_id=tenant_id, name="Employee PF", code="EPF_EE", component_type="DEDUCTION", calc_type="PCT_OF_BASIC", default_value=12.0, is_taxable=False),
                SalaryComponent(tenant_id=tenant_id, name="Employee ESI", code="ESI_EE", component_type="DEDUCTION", calc_type="FIXED", default_value=0.75, is_taxable=False),
                SalaryComponent(tenant_id=tenant_id, name="Professional Tax", code="PT", component_type="DEDUCTION", calc_type="FIXED", default_value=200.0, is_taxable=False),
            ]
        )

    # Default Effective-Dated Configurable Indian Statutory Rules
    if not db.query(PayrollStatutoryRule).filter(PayrollStatutoryRule.tenant_id == tenant_id).first():
        eff = date(2025, 4, 1)
        db.add_all(
            [
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="PF",
                    state="ALL",
                    effective_from=eff,
                    config_json={
                        "employee_rate": 0.12,
                        "employer_epf_rate": 0.0367,
                        "employer_eps_rate": 0.0833,
                        "wage_ceiling": 15000,
                        "cap_at_ceiling": True,
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="ESI",
                    state="ALL",
                    effective_from=eff,
                    config_json={
                        "gross_ceiling": 21000,
                        "employee_rate": 0.0075,
                        "employer_rate": 0.0325,
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="PT",
                    state="Maharashtra",
                    effective_from=eff,
                    config_json={
                        "slabs": [
                            {"min": 0, "max": 7500, "tax": 0},
                            {"min": 7501, "max": 10000, "tax": 175},
                            {"min": 10001, "max": 99999999, "tax": 200, "feb_tax": 300},
                        ]
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="PT",
                    state="Karnataka",
                    effective_from=eff,
                    config_json={
                        "slabs": [
                            {"min": 0, "max": 24999, "tax": 0},
                            {"min": 25000, "max": 99999999, "tax": 200},
                        ]
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="TDS_NEW",
                    state="ALL",
                    effective_from=eff,
                    config_json={
                        "standard_deduction": 75000,
                        "rebate_87a_limit": 1200000,
                        "cess_rate": 0.04,
                        "slabs": [
                            {"up_to": 400000, "rate": 0.0},
                            {"up_to": 800000, "rate": 0.05},
                            {"up_to": 1200000, "rate": 0.10},
                            {"up_to": 1600000, "rate": 0.15},
                            {"up_to": 2000000, "rate": 0.20},
                            {"up_to": 2400000, "rate": 0.25},
                            {"up_to": None, "rate": 0.30},
                        ],
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="TDS_OLD",
                    state="ALL",
                    effective_from=eff,
                    config_json={
                        "standard_deduction": 50000,
                        "rebate_87a_limit": 500000,
                        "cess_rate": 0.04,
                        "slabs": [
                            {"up_to": 250000, "rate": 0.0},
                            {"up_to": 500000, "rate": 0.05},
                            {"up_to": 1000000, "rate": 0.20},
                            {"up_to": None, "rate": 0.30},
                        ],
                    },
                ),
                PayrollStatutoryRule(
                    tenant_id=tenant_id,
                    rule_type="GRATUITY",
                    state="ALL",
                    effective_from=eff,
                    config_json={
                        "min_years_service": 5,
                        "days_factor": 15,
                        "month_working_days": 26,
                    },
                ),
            ]
        )

    # Default Automation Workflow Rules
    if not db.query(WorkflowRule).filter(WorkflowRule.tenant_id == tenant_id).first():
        db.add_all(
            [
                WorkflowRule(
                    tenant_id=tenant_id,
                    name="Monthly Leave Balance Accrual",
                    trigger_event="LEAVE_ACCRUAL",
                    cron_schedule="0 1 1 * *",
                    action_type="ACCRUE_LEAVES",
                ),
                WorkflowRule(
                    tenant_id=tenant_id,
                    name="Probation Completion Reminders (7 days prior)",
                    trigger_event="PROBATION_DUE",
                    cron_schedule="0 9 * * *",
                    action_type="NOTIFY_HR_AND_MANAGER",
                ),
                WorkflowRule(
                    tenant_id=tenant_id,
                    name="Birthday & Work Anniversary Greetings",
                    trigger_event="BIRTHDAY_ANNIVERSARY",
                    cron_schedule="0 8 * * *",
                    action_type="SEND_GREETINGS",
                ),
                WorkflowRule(
                    tenant_id=tenant_id,
                    name="Document Expiry Alerts (30 days prior)",
                    trigger_event="DOC_EXPIRY",
                    cron_schedule="0 9 * * 1",
                    action_type="NOTIFY_DOCUMENT_OWNER",
                ),
                WorkflowRule(
                    tenant_id=tenant_id,
                    name="Monthly Payroll Reminder (25th of month)",
                    trigger_event="PAYROLL_REMINDER",
                    cron_schedule="0 10 25 * *",
                    action_type="NOTIFY_PAYROLL_ADMIN",
                ),
            ]
        )

    # Default System Settings
    if not db.query(SystemSetting).filter(SystemSetting.tenant_id == tenant_id).first():
        db.add_all(
            [
                SystemSetting(
                    tenant_id=tenant_id,
                    category="attendance",
                    key="policy",
                    value_json={
                        "grace_minutes": 15,
                        "overtime_multiplier": 2.0,
                        "geo_fencing_enabled": False,
                        "max_correction_days": 7,
                    },
                ),
                SystemSetting(
                    tenant_id=tenant_id,
                    category="dpdp",
                    key="privacy",
                    value_json={
                        "act": "DPDP Act 2023 (India)",
                        "consent_required": True,
                        "pii_encryption": "AES-256-Fernet",
                        "retention_days": 2555,
                    },
                ),
            ]
        )

    db.flush()
    return roles_by_name
