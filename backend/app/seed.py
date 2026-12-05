import calendar
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import encrypt_pii, hash_password
from app.models import (
    Announcement,
    Asset,
    AssetAssignment,
    Attendance,
    Branch,
    BusinessUnit,
    Candidate,
    Department,
    Designation,
    Employee,
    EmployeeBankDetail,
    EmployeeLoan,
    Goal,
    HelpdeskTicket,
    Interview,
    LeaveApplication,
    LeaveBalance,
    LeaveType,
    Notification,
    Organization,
    PerformanceCycle,
    PerformanceReview,
    RecruitmentJob,
    Reimbursement,
    SalaryStructure,
    Shift,
    ShiftAssignment,
    Tenant,
    TrainingEnrollment,
    TrainingProgram,
    User,
    UserRole,
)
from app.services.payroll_engine import finalize_payroll_run, run_payroll_preview
from app.services.tenant_bootstrap import bootstrap_tenant_defaults

DEMO_PASSWORD = "YdmHrms@2026!"


def seed_database(db: Session) -> dict:
    existing_ydm = db.query(Tenant).filter(Tenant.slug == "ydm-tech").first()
    if existing_ydm:
        return {"status": "already_seeded", "tenant_id": existing_ydm.id}

    # 1. Primary Tenant: YDM Technologies Pvt Ltd
    t_ydm = Tenant(
        slug="ydm-tech",
        name="YDM Technologies Pvt Ltd",
        status="ACTIVE",
        plan="ENTERPRISE",
        timezone="Asia/Kolkata",
        currency="INR",
    )
    db.add(t_ydm)
    db.flush()

    roles_ydm = bootstrap_tenant_defaults(db, t_ydm.id)

    org_ydm = Organization(
        tenant_id=t_ydm.id,
        legal_name="YDM Technologies Private Limited",
        trade_name="YDM – Your Digital Manager",
        industry="Enterprise SaaS & Cloud Software",
        website="https://ydmhrms.in",
        email="hr@ydm.in",
        phone="+91-80-4567-8900",
        gstin="29AAACY1234F1Z5",
        pan="AAACY1234F",
        tan="BLRY04567A",
        pf_establishment_code="PYBOM1234567000",
        esi_code="53000123450001001",
        address_line1="12th Floor, Prestige Tech Park, Outer Ring Road",
        city="Bengaluru",
        state="Karnataka",
        pincode="560103",
        employee_code_prefix="YDM",
        employee_code_seq=1010,
    )
    db.add(org_ydm)

    bu_core = BusinessUnit(tenant_id=t_ydm.id, name="Digital Products & Platform", code="BU-PROD")
    bu_ops = BusinessUnit(tenant_id=t_ydm.id, name="Enterprise Operations", code="BU-OPS")
    db.add_all([bu_core, bu_ops])
    db.flush()

    br_blr = Branch(
        tenant_id=t_ydm.id,
        name="Bengaluru HQ",
        code="BLR-HQ",
        city="Bengaluru",
        state="Karnataka",
        address="Prestige Tech Park, Marathahalli, Bengaluru 560103",
        is_headquarters=True,
        latitude=12.9429,
        longitude=77.6974,
    )
    br_mum = Branch(
        tenant_id=t_ydm.id,
        name="Mumbai BKC",
        code="MUM-BKC",
        city="Mumbai",
        state="Maharashtra",
        address="One BKC, Bandra Kurla Complex, Mumbai 400051",
    )
    br_del = Branch(
        tenant_id=t_ydm.id,
        name="Gurugram CyberHub",
        code="DEL-GGN",
        city="Gurugram",
        state="Haryana",
        address="DLF Cyber City Phase III, Gurugram 122002",
    )
    db.add_all([br_blr, br_mum, br_del])
    db.flush()

    dept_eng = Department(tenant_id=t_ydm.id, name="Engineering", code="ENG", business_unit_id=bu_core.id, cost_center="CC-101")
    dept_hr = Department(tenant_id=t_ydm.id, name="People & Culture", code="HR", business_unit_id=bu_ops.id, cost_center="CC-102")
    dept_fin = Department(tenant_id=t_ydm.id, name="Finance & Payroll", code="FIN", business_unit_id=bu_ops.id, cost_center="CC-103")
    dept_sales = Department(tenant_id=t_ydm.id, name="Enterprise Sales", code="SALES", business_unit_id=bu_core.id, cost_center="CC-104")
    dept_prod = Department(tenant_id=t_ydm.id, name="Product & Design", code="PROD", business_unit_id=bu_core.id, cost_center="CC-105")
    db.add_all([dept_eng, dept_hr, dept_fin, dept_sales, dept_prod])
    db.flush()

    des_vp = Designation(tenant_id=t_ydm.id, title="VP of Engineering", code="VP-ENG", grade="L7", level=7, department_id=dept_eng.id)
    des_em = Designation(tenant_id=t_ydm.id, title="Engineering Manager", code="ENG-MGR", grade="L6", level=6, department_id=dept_eng.id)
    des_sse = Designation(tenant_id=t_ydm.id, title="Senior Software Engineer", code="SSE", grade="L4", level=4, department_id=dept_eng.id)
    des_se = Designation(tenant_id=t_ydm.id, title="Software Engineer", code="SE", grade="L3", level=3, department_id=dept_eng.id)
    des_hr = Designation(tenant_id=t_ydm.id, title="Head of People Operations", code="HR-HEAD", grade="L6", level=6, department_id=dept_hr.id)
    des_pay = Designation(tenant_id=t_ydm.id, title="Payroll & Compliance Lead", code="PAY-LEAD", grade="L5", level=5, department_id=dept_fin.id)
    des_rec = Designation(tenant_id=t_ydm.id, title="Talent Acquisition Specialist", code="TA-SPEC", grade="L4", level=4, department_id=dept_hr.id)
    des_pm = Designation(tenant_id=t_ydm.id, title="Senior Product Manager", code="SR-PM", grade="L5", level=5, department_id=dept_prod.id)
    des_ae = Designation(tenant_id=t_ydm.id, title="Account Executive", code="AE", grade="L4", level=4, department_id=dept_sales.id)
    des_aud = Designation(tenant_id=t_ydm.id, title="Internal Compliance Auditor", code="AUD", grade="L5", level=5, department_id=dept_fin.id)
    db.add_all([des_vp, des_em, des_sse, des_se, des_hr, des_pay, des_rec, des_pm, des_ae, des_aud])
    db.flush()

    pw_hash = hash_password(DEMO_PASSWORD)
    now = datetime.now(timezone.utc)
    today = date.today()

    # Employees + Users
    people_spec = [
        ("YDM1001", "Aarav", "Sharma", "admin@ydm.in", "Organization Admin", dept_eng, des_vp, br_blr, "Karnataka", 2800000, date(2020, 4, 15), date(1988, 6, 12), None),
        ("YDM1002", "Priya", "Nair", "hr@ydm.in", "HR Admin", dept_hr, des_hr, br_blr, "Karnataka", 1950000, date(2021, 2, 1), date(1991, today.month, today.day), "YDM1001"),
        ("YDM1003", "Rohan", "Kulkarni", "payroll@ydm.in", "Payroll Admin", dept_fin, des_pay, br_mum, "Maharashtra", 1680000, date(2021, 7, 10), date(1990, 11, 22), "YDM1001"),
        ("YDM1004", "Vikram", "Mehta", "manager@ydm.in", "Manager", dept_eng, des_em, br_blr, "Karnataka", 2400000, date(2021, 9, 1), date(1989, 3, 18), "YDM1001"),
        ("YDM1005", "Ananya", "Iyer", "employee@ydm.in", "Employee", dept_eng, des_sse, br_blr, "Karnataka", 1500000, date(2023, 3, 6), date(1995, 8, 25), "YDM1004"),
        ("YDM1006", "Kabir", "Verma", "recruiter@ydm.in", "Recruiter", dept_hr, des_rec, br_del, "Haryana", 1080000, date(2023, 11, 1), date(1994, 4, 9), "YDM1002"),
        ("YDM1007", "Meera", "Deshmukh", "auditor@ydm.in", "Auditor", dept_fin, des_aud, br_mum, "Maharashtra", 1320000, date(2022, 6, 15), date(1992, 9, 30), "YDM1001"),
        ("YDM1008", "Siddharth", "Rao", "siddharth.rao@ydm.in", "Employee", dept_eng, des_se, br_blr, "Karnataka", 960000, today - timedelta(days=175), date(1998, 1, 14), "YDM1004"),
        ("YDM1009", "Neha", "Kapoor", "neha.kapoor@ydm.in", "Department Head", dept_prod, des_pm, br_mum, "Maharashtra", 2100000, date(2022, 1, 10), date(1991, 12, 20), "YDM1001"),
        ("YDM1010", "Arjun", "Malhotra", "arjun.malhotra@ydm.in", "Employee", dept_sales, des_ae, br_del, "Haryana", 1140000, date(2024, 5, 1), date(1996, 5, 19), "YDM1009"),
    ]

    emp_by_code = {}
    user_by_email = {}
    for idx, (code, fn, ln, email, role_name, dept, desig, br, state, ctc, doj, dob, mgr_code) in enumerate(people_spec):
        usr = User(
            tenant_id=t_ydm.id,
            email=email,
            full_name=f"{fn} {ln}",
            password_hash=pw_hash,
            is_active=True,
            is_verified=True,
            dpdp_consent_given_at=now,
        )
        db.add(usr)
        db.flush()
        user_by_email[email] = usr

        db.add(UserRole(tenant_id=t_ydm.id, user_id=usr.id, role_id=roles_ydm[role_name].id))

        prob_end = doj + timedelta(days=180)
        confirmed_on = prob_end if prob_end < today else None
        emp = Employee(
            tenant_id=t_ydm.id,
            user_id=usr.id,
            employee_code=code,
            first_name=fn,
            last_name=ln,
            work_email=email,
            phone=f"+9198450{10000 + idx}",
            date_of_birth=dob,
            gender="Female" if fn in {"Priya", "Ananya", "Meera", "Neha"} else "Male",
            branch_id=br.id,
            department_id=dept.id,
            designation_id=desig.id,
            reporting_manager_id=emp_by_code[mgr_code].id if mgr_code and mgr_code in emp_by_code else None,
            employment_type="FULL_TIME",
            lifecycle_stage="ACTIVE" if confirmed_on else "ONBOARDING",
            status="ACTIVE",
            date_of_joining=doj,
            probation_end_date=prob_end,
            confirmation_date=confirmed_on,
            work_location=br.city,
            work_state=state,
            pan_enc=encrypt_pii(f"ABCDE{1234 + idx}F"),
            aadhaar_enc=encrypt_pii(f"45678901{2340 + idx}"),
            uan_number=f"1009876543{10 + idx}",
            tax_regime="NEW",
            emergency_contacts=[{"name": f"{ln} Family", "relation": "Spouse/Parent", "phone": f"+9198111{20000 + idx}"}],
        )
        db.add(emp)
        db.flush()
        emp_by_code[code] = emp

        db.add(
            EmployeeBankDetail(
                tenant_id=t_ydm.id,
                employee_id=emp.id,
                account_holder_name=f"{fn} {ln}",
                bank_name="HDFC Bank" if idx % 2 == 0 else "ICICI Bank",
                branch_name=f"{br.city} Main",
                account_number_enc=encrypt_pii(f"50100234567{890 + idx}"),
                ifsc_code_enc=encrypt_pii("HDFC0000412" if idx % 2 == 0 else "ICIC0000189"),
                is_verified=True,
            )
        )

        # Monthly breakdown of CTC
        monthly_gross = round(ctc / 12.0, 2)
        basic = round(monthly_gross * 0.45, 2)
        hra = round(basic * 0.50, 2)
        conv = 1600.0
        special = max(0.0, round(monthly_gross - basic - hra - conv, 2))
        db.add(
            SalaryStructure(
                tenant_id=t_ydm.id,
                employee_id=emp.id,
                name=f"Standard CTC ₹{ctc // 100000}L",
                effective_from=doj,
                ctc_annual=ctc,
                basic_monthly=basic,
                hra_monthly=hra,
                conveyance_monthly=conv,
                special_allowance_monthly=special,
                pf_applicable=True,
                esi_applicable=(monthly_gross <= 21000),
                pt_applicable=True,
            )
        )

    dept_eng.head_employee_id = emp_by_code["YDM1001"].id
    dept_hr.head_employee_id = emp_by_code["YDM1002"].id
    dept_fin.head_employee_id = emp_by_code["YDM1003"].id
    dept_prod.head_employee_id = emp_by_code["YDM1009"].id

    # Shift Assignments
    gen_shift = db.query(Shift).filter(Shift.tenant_id == t_ydm.id, Shift.code == "GEN").first()
    if gen_shift:
        for emp in emp_by_code.values():
            db.add(
                ShiftAssignment(
                    tenant_id=t_ydm.id,
                    employee_id=emp.id,
                    shift_id=gen_shift.id,
                    effective_from=emp.date_of_joining,
                )
            )

    # Leave Balances & Applications
    leave_types = db.query(LeaveType).filter(LeaveType.tenant_id == t_ydm.id).all()
    lt_by_code = {lt.code: lt for lt in leave_types}
    for emp in emp_by_code.values():
        for lt in leave_types:
            if lt.code in {"CL", "SL", "EL", "PL"}:
                db.add(
                    LeaveBalance(
                        tenant_id=t_ydm.id,
                        employee_id=emp.id,
                        leave_type_id=lt.id,
                        year=today.year,
                        allocated=float(lt.annual_quota),
                        accrued=round(float(lt.annual_quota) * 0.75, 2),
                        used=2.0 if lt.code == "CL" else 1.0 if lt.code == "SL" else 0.0,
                    )
                )

    db.add_all(
        [
            LeaveApplication(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1005"].id,
                leave_type_id=lt_by_code["CL"].id,
                start_date=today + timedelta(days=5),
                end_date=today + timedelta(days=6),
                days_count=2.0,
                reason="Family function in Chennai",
                status="PENDING",
            ),
            LeaveApplication(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1008"].id,
                leave_type_id=lt_by_code["SL"].id,
                start_date=today - timedelta(days=3),
                end_date=today - timedelta(days=3),
                days_count=1.0,
                reason="Viral fever rest",
                status="APPROVED",
                approver_l1_id=emp_by_code["YDM1004"].id,
            ),
        ]
    )

    # Attendance for last 5 working days
    for d_off in range(1, 6):
        att_day = today - timedelta(days=d_off)
        if att_day.weekday() >= 5:
            continue
        for idx, emp in enumerate(emp_by_code.values()):
            ci = datetime(att_day.year, att_day.month, att_day.day, 9, 25 + (idx % 4) * 10, tzinfo=timezone.utc)
            co = datetime(att_day.year, att_day.month, att_day.day, 18, 35, tzinfo=timezone.utc)
            db.add(
                Attendance(
                    tenant_id=t_ydm.id,
                    employee_id=emp.id,
                    date=att_day,
                    shift_id=gen_shift.id if gen_shift else None,
                    check_in=ci,
                    check_out=co,
                    break_minutes=45,
                    work_minutes=505,
                    overtime_minutes=25 if idx % 3 == 0 else 0,
                    status="PRESENT",
                    source="WEB",
                    is_late=(idx % 4 == 3),
                )
            )

    # Loan + Previous Month Paid Payroll Run (with Payslips)
    db.add(
        EmployeeLoan(
            tenant_id=t_ydm.id,
            employee_id=emp_by_code["YDM1008"].id,
            loan_type="SALARY_ADVANCE",
            principal_amount=30000.0,
            monthly_emi=5000.0,
            remaining_balance=25000.0,
            status="ACTIVE",
            disbursed_on=today - timedelta(days=45),
        )
    )

    prev_month = today.month - 1 if today.month > 1 else 12
    prev_year = today.year if today.month > 1 else today.year - 1
    prev_run = run_payroll_preview(db, t_ydm.id, prev_month, prev_year, user_by_email["payroll@ydm.in"].id)
    finalize_payroll_run(db, t_ydm.id, prev_run, user_by_email["payroll@ydm.in"].id)

    # Recruitment Jobs & Candidates
    job1 = RecruitmentJob(
        tenant_id=t_ydm.id,
        title="Staff Backend Engineer (Python / FastAPI)",
        job_code="REQ-2026-01",
        department_id=dept_eng.id,
        branch_id=br_blr.id,
        experience_range="5-8 Years",
        salary_min_inr=2400000,
        salary_max_inr=3400000,
        openings=2,
        status="OPEN",
        description="Architect multi-tenant distributed APIs and Indian payroll computation services.",
        requirements="Python 3.12, FastAPI, PostgreSQL, Redis, AWS",
        hiring_manager_id=emp_by_code["YDM1004"].id,
    )
    job2 = RecruitmentJob(
        tenant_id=t_ydm.id,
        title="Product Designer (Design Systems)",
        job_code="REQ-2026-02",
        department_id=dept_prod.id,
        branch_id=br_mum.id,
        experience_range="3-6 Years",
        salary_min_inr=1600000,
        salary_max_inr=2400000,
        openings=1,
        status="OPEN",
        description="Craft crisp B2B SaaS workflows inspired by Linear and Stripe.",
        requirements="Figma, Design Tokens, Accessibility WCAG AA",
        hiring_manager_id=emp_by_code["YDM1009"].id,
    )
    db.add_all([job1, job2])
    db.flush()

    c1 = Candidate(
        tenant_id=t_ydm.id,
        job_id=job1.id,
        full_name="Karthik Subramanian",
        email="karthik.sub@example.in",
        phone="+919900112233",
        current_company="Razorpay",
        total_experience_years=6.0,
        expected_ctc_inr=3000000,
        notice_period_days=30,
        stage="INTERVIEW",
        rating=5,
    )
    c2 = Candidate(
        tenant_id=t_ydm.id,
        job_id=job1.id,
        full_name="Divya Krishnan",
        email="divya.k@example.in",
        phone="+919900445566",
        current_company="Freshworks",
        total_experience_years=4.5,
        expected_ctc_inr=2500000,
        notice_period_days=45,
        stage="SHORTLISTED",
        rating=4,
    )
    c3 = Candidate(
        tenant_id=t_ydm.id,
        job_id=job2.id,
        full_name="Ishaan Joshi",
        email="ishaan.joshi@example.in",
        phone="+919820112244",
        current_company="Zoho",
        total_experience_years=3.5,
        expected_ctc_inr=1900000,
        notice_period_days=30,
        stage="OFFER_RELEASED",
        offer_ctc_inr=1950000,
        offer_status="RELEASED",
        rating=5,
    )
    db.add_all([c1, c2, c3])
    db.flush()

    db.add(
        Interview(
            tenant_id=t_ydm.id,
            candidate_id=c1.id,
            round_name="System Design & Architecture",
            interviewer_id=emp_by_code["YDM1004"].id,
            scheduled_at=now + timedelta(days=1, hours=2),
            meeting_link="https://meet.ydm.in/arch-round-1",
            status="SCHEDULED",
        )
    )

    # Performance Cycle, Goals & Reviews
    cycle = PerformanceCycle(
        tenant_id=t_ydm.id,
        name=f"FY {today.year}-{str(today.year + 1)[-2:]} Annual Appraisal",
        cycle_type="ANNUAL",
        start_date=date(today.year, 4, 1),
        end_date=date(today.year + 1, 3, 31),
        status="ACTIVE",
    )
    db.add(cycle)
    db.flush()

    db.add_all(
        [
            Goal(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1005"].id,
                cycle_id=cycle.id,
                title="Reduce API p95 latency below 120ms across core endpoints",
                goal_type="OKR",
                weightage=40,
                progress_percent=78,
                target_value="<120ms",
                current_value="132ms",
                due_date=today + timedelta(days=45),
            ),
            Goal(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1008"].id,
                cycle_id=cycle.id,
                title="Achieve 95% automated unit test coverage on Payroll module",
                goal_type="KPI",
                weightage=50,
                progress_percent=85,
                target_value="95%",
                current_value="88%",
                due_date=today + timedelta(days=30),
            ),
        ]
    )
    db.add(
        PerformanceReview(
            tenant_id=t_ydm.id,
            cycle_id=cycle.id,
            employee_id=emp_by_code["YDM1005"].id,
            reviewer_id=emp_by_code["YDM1004"].id,
            self_rating=4.5,
            self_assessment="Delivered multi-tenant RBAC and optimized PostgreSQL indexing.",
            status="PENDING_MANAGER",
        )
    )

    # Reimbursements, Assets, Training, Helpdesk, Announcements
    db.add_all(
        [
            Reimbursement(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1010"].id,
                category="TRAVEL",
                title="Client visit Bengaluru to Mumbai flights",
                expense_date=today - timedelta(days=4),
                amount_inr=11450.0,
                description="Round-trip Indigo economy ticket for enterprise demo",
                status="PENDING",
            ),
            Reimbursement(
                tenant_id=t_ydm.id,
                employee_id=emp_by_code["YDM1005"].id,
                category="FOOD",
                title="Team sprint release dinner",
                expense_date=today - timedelta(days=8),
                amount_inr=3850.0,
                status="APPROVED",
                approved_by=emp_by_code["YDM1004"].id,
            ),
        ]
    )

    a1 = Asset(
        tenant_id=t_ydm.id,
        asset_tag="YDM-LAP-001",
        name="MacBook Pro 14 M3 Pro",
        category="LAPTOP",
        brand_model="Apple M3 Pro 18GB/512GB",
        serial_number="C02YDM00198",
        purchase_date=date(2024, 2, 10),
        purchase_cost_inr=199900.0,
        status="ASSIGNED",
    )
    a2 = Asset(
        tenant_id=t_ydm.id,
        asset_tag="YDM-LAP-002",
        name="ThinkPad X1 Carbon Gen 12",
        category="LAPTOP",
        brand_model="Lenovo Core Ultra 7 32GB",
        serial_number="PF4YDM00211",
        purchase_date=date(2025, 1, 15),
        purchase_cost_inr=154000.0,
        status="AVAILABLE",
    )
    db.add_all([a1, a2])
    db.flush()
    db.add(
        AssetAssignment(
            tenant_id=t_ydm.id,
            asset_id=a1.id,
            employee_id=emp_by_code["YDM1005"].id,
            assigned_date=date(2024, 2, 15),
        )
    )

    tp1 = TrainingProgram(
        tenant_id=t_ydm.id,
        title="DPDP Act 2023 & Enterprise Data Security",
        category="COMPLIANCE",
        trainer_name="Meera Deshmukh",
        start_date=today + timedelta(days=3),
        end_date=today + timedelta(days=10),
        duration_hours=6,
        max_seats=50,
        description="Mandatory training on handling employee PII under India's DPDP Act 2023.",
    )
    db.add(tp1)
    db.flush()
    db.add(
        TrainingEnrollment(
            tenant_id=t_ydm.id,
            program_id=tp1.id,
            employee_id=emp_by_code["YDM1005"].id,
            status="IN_PROGRESS",
            completion_percent=60,
        )
    )

    db.add(
        HelpdeskTicket(
            tenant_id=t_ydm.id,
            ticket_number="HD-2026-0001",
            employee_id=emp_by_code["YDM1008"].id,
            category="PAYROLL",
            priority="MEDIUM",
            subject="Form 16 & Tax Regime Switch Inquiry",
            description="Requesting clarification on switching from Old to New regime before payroll cutoff.",
            status="OPEN",
            assigned_to_user_id=user_by_email["payroll@ydm.in"].id,
            sla_due_at=now + timedelta(hours=24),
        )
    )

    db.add_all(
        [
            Announcement(
                tenant_id=t_ydm.id,
                title="FY 2026-27 Investment Declaration Window Open",
                content="Please submit your Section 80C/80D proofs or confirm New Tax Regime selection before the 20th of this month.",
                category="POLICY",
                is_pinned=True,
                published_by=user_by_email["payroll@ydm.in"].id,
            ),
            Announcement(
                tenant_id=t_ydm.id,
                title="Annual Townhall & Recognition Awards",
                content="Join us this Friday at 4:00 PM IST across Bengaluru HQ, Mumbai BKC, and Zoom for our Q4 townhall.",
                category="EVENT",
                is_pinned=False,
                published_by=user_by_email["hr@ydm.in"].id,
            ),
        ]
    )

    db.add(
        Notification(
            tenant_id=t_ydm.id,
            user_id=user_by_email["admin@ydm.in"].id,
            title="Welcome to YDM HRMS",
            message="Your enterprise multi-tenant workspace is configured with India Payroll & DPDP compliance.",
            category="SYSTEM",
            link="/dashboard",
        )
    )

    # 2. Second Isolated Tenant: Bharat FinServe Ltd
    t_fin = Tenant(
        slug="bharat-finserve",
        name="Bharat FinServe Ltd",
        status="ACTIVE",
        plan="GROWTH",
        timezone="Asia/Kolkata",
        currency="INR",
    )
    db.add(t_fin)
    db.flush()
    roles_fin = bootstrap_tenant_defaults(db, t_fin.id)
    db.add(
        Organization(
            tenant_id=t_fin.id,
            legal_name="Bharat FinServe Limited",
            trade_name="Bharat FinServe",
            city="Mumbai",
            state="Maharashtra",
            employee_code_prefix="BFS",
        )
    )
    u_fin = User(
        tenant_id=t_fin.id,
        email="admin@bharatfinserve.in",
        full_name="Rajeshwar Singh",
        password_hash=pw_hash,
        is_active=True,
        is_verified=True,
    )
    db.add(u_fin)
    db.flush()
    db.add(UserRole(tenant_id=t_fin.id, user_id=u_fin.id, role_id=roles_fin["Organization Admin"].id))
    db.add(
        Employee(
            tenant_id=t_fin.id,
            user_id=u_fin.id,
            employee_code="BFS1001",
            first_name="Rajeshwar",
            last_name="Singh",
            work_email="admin@bharatfinserve.in",
            date_of_joining=date(2022, 5, 1),
            work_state="Maharashtra",
            status="ACTIVE",
        )
    )

    # 3. Platform Super Admin in YDM tenant
    u_super = User(
        tenant_id=t_ydm.id,
        email="superadmin@ydm.in",
        full_name="YDM Platform Super Admin",
        password_hash=pw_hash,
        is_active=True,
        is_verified=True,
    )
    db.add(u_super)
    db.flush()
    db.add(UserRole(tenant_id=t_ydm.id, user_id=u_super.id, role_id=roles_ydm["Super Admin"].id))

    db.commit()
    return {"status": "seeded", "tenant_id": t_ydm.id, "second_tenant_id": t_fin.id}


if __name__ == "__main__":
    db = SessionLocal()
    try:
        res = seed_database(db)
        print("Seed result:", res)
    finally:
        db.close()
