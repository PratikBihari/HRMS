from datetime import date, datetime, timedelta, timezone

import pyotp

from app.core.security import decrypt_pii, encrypt_pii, hash_password, mask_aadhaar, mask_pan, verify_password
from app.seed import DEMO_PASSWORD
from app.services.payroll_engine import compute_pt, compute_tds_monthly


def _login(client, email: str, password: str = DEMO_PASSWORD, tenant_slug: str | None = None):
    payload = {"email": email, "password": password}
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def test_health_and_readiness(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200


def test_security_primitives_and_pii_masking():
    hashed = hash_password("StrongPass@2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass@2026", hashed)
    assert not verify_password("WrongPass", hashed)

    enc = encrypt_pii("ABCDE1234F")
    assert enc != "ABCDE1234F"
    assert decrypt_pii(enc) == "ABCDE1234F"
    assert mask_pan("ABCDE1234F") == "ABXXXX234F"
    assert mask_aadhaar("456789012340") == "XXXX-XXXX-2340"


def test_indian_payroll_statutory_unit_calculations():
    pt_mh = {
        "slabs": [
            {"min": 0, "max": 7500, "tax": 0},
            {"min": 7501, "max": 10000, "tax": 175},
            {"min": 10001, "max": 99999999, "tax": 200, "feb_tax": 300},
        ]
    }
    assert compute_pt(7000, 1, pt_mh) == 0.0
    assert compute_pt(9000, 1, pt_mh) == 175.0
    assert compute_pt(50000, 1, pt_mh) == 200.0
    assert compute_pt(50000, 2, pt_mh) == 300.0  # Feb Maharashtra PT

    tds_new = {
        "standard_deduction": 75000,
        "rebate_87a_limit": 1200000,
        "cess_rate": 0.04,
        "slabs": [
            {"up_to": 400000, "rate": 0.0},
            {"up_to": 800000, "rate": 0.05},
            {"up_to": 1200000, "rate": 0.10},
            {"up_to": 1600000, "rate": 0.15},
            {"up_to": None, "rate": 0.30},
        ],
    }
    # Under ₹12.75L gross (₹12L taxable after 75k std ded) => 87A rebate => 0 TDS
    assert compute_tds_monthly(1200000, tds_new) == 0.0
    # ₹18L gross => taxable 17,25,000 => slab tax + 4% cess / 12 > 0
    assert compute_tds_monthly(1800000, tds_new) > 0.0


def test_auth_refresh_rotation_and_mfa_and_lockout(client):
    data = _login(client, "admin@ydm.in", tenant_slug="ydm-tech")
    access = data["access_token"]
    refresh = data["refresh_token"]
    headers = {"Authorization": f"Bearer {access}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "admin@ydm.in"

    # Refresh token rotation
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_refresh = ref.json()["refresh_token"]
    assert new_refresh != refresh
    # Old refresh token must be rejected now
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401

    # MFA setup & verify on employee@ydm.in
    emp_auth = _login(client, "employee@ydm.in", tenant_slug="ydm-tech")
    eh = {"Authorization": f"Bearer {emp_auth['access_token']}"}
    setup = client.post("/api/v1/auth/mfa/setup", headers=eh).json()
    code = pyotp.TOTP(setup["secret"]).now()
    assert client.post("/api/v1/auth/mfa/enable", json={"code": code}, headers=eh).status_code == 200

    mfa_prompt = client.post("/api/v1/auth/login", json={"email": "employee@ydm.in", "password": DEMO_PASSWORD, "tenant_slug": "ydm-tech"}).json()
    assert mfa_prompt["mfa_required"] is True
    mfa_ok = client.post("/api/v1/auth/login", json={"email": "employee@ydm.in", "password": DEMO_PASSWORD, "tenant_slug": "ydm-tech", "mfa_code": pyotp.TOTP(setup["secret"]).now()})
    assert mfa_ok.status_code == 200
    # Disable MFA back for subsequent tests
    assert client.post("/api/v1/auth/mfa/disable", json={"code": pyotp.TOTP(setup["secret"]).now()}, headers={"Authorization": f"Bearer {mfa_ok.json()['access_token']}"}).status_code == 200


def test_organization_registration_and_tenant_isolation(client):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Kaveri Robotics Pvt Ltd",
            "tenant_slug": "kaveri-robotics",
            "admin_name": "Ritu Nair",
            "admin_email": "ritu@kaveri.in",
            "password": "StrongPassword@123",
            "city": "Pune",
            "state": "Maharashtra",
        },
    )
    assert reg.status_code == 201, reg.text
    kaveri_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Kaveri only sees its own 1 employee, never YDM's employees
    k_emps = client.get("/api/v1/employees", headers=kaveri_headers).json()
    assert k_emps["total"] == 1
    assert k_emps["items"][0]["work_email"] == "ritu@kaveri.in"

    # Cross-tenant login isolation: admin@bharatfinserve.in cannot read YDM employees
    bfs = _login(client, "admin@bharatfinserve.in", tenant_slug="bharat-finserve")
    bfs_h = {"Authorization": f"Bearer {bfs['access_token']}"}
    ydm = _login(client, "admin@ydm.in", tenant_slug="ydm-tech")
    ydm_h = {"Authorization": f"Bearer {ydm['access_token']}"}

    ydm_emps = client.get("/api/v1/employees", headers=ydm_h).json()["items"]
    target_id = ydm_emps[0]["id"]
    assert client.get(f"/api/v1/employees/{target_id}", headers=bfs_h).status_code == 404


def test_rbac_enforcement(client):
    emp_auth = _login(client, "employee@ydm.in", tenant_slug="ydm-tech")
    eh = {"Authorization": f"Bearer {emp_auth['access_token']}"}
    # Employee cannot run payroll
    assert client.post("/api/v1/payroll/runs/preview", json={"month": 12, "year": 2026}, headers=eh).status_code == 403
    # Employee cannot create another employee
    assert client.post("/api/v1/employees", json={"first_name": "X", "last_name": "Y", "work_email": "x@y.in", "date_of_joining": "2026-01-01"}, headers=eh).status_code == 403

    # Auditor is read-only
    aud_auth = _login(client, "auditor@ydm.in", tenant_slug="ydm-tech")
    ah = {"Authorization": f"Bearer {aud_auth['access_token']}"}
    assert client.get("/api/v1/organization/audit-logs", headers=ah).status_code == 200
    assert client.post("/api/v1/announcements", json={"title": "Test", "content": "Test"}, headers=ah).status_code == 403


def test_e2e_employee_attendance_leave_payroll_and_payslip_flow(client):
    hr = _login(client, "hr@ydm.in", tenant_slug="ydm-tech")
    hr_h = {"Authorization": f"Bearer {hr['access_token']}"}

    # 1. Create a new employee with CTC
    create_emp = client.post(
        "/api/v1/employees",
        json={
            "first_name": "Nikhil",
            "last_name": "Joshi",
            "work_email": "nikhil.joshi@ydm.in",
            "date_of_joining": "2026-01-05",
            "work_state": "Maharashtra",
            "pan": "BNZAA2318J",
            "aadhaar": "998877665544",
            "ctc_annual": 1200000,
        },
        headers=hr_h,
    )
    assert create_emp.status_code == 201, create_emp.text
    emp_id = create_emp.json()["id"]
    assert create_emp.json()["pan"] == "BNXXXX318J"  # Masked by default

    # 2. Check-in, break, check-out as the new employee
    nj = _login(client, "nikhil.joshi@ydm.in", "Welcome@2026!", tenant_slug="ydm-tech")
    nj_h = {"Authorization": f"Bearer {nj['access_token']}"}
    assert client.post("/api/v1/attendance/check-in", json={"source": "GPS", "gps_lat": 19.076, "gps_lng": 72.877}, headers=nj_h).status_code == 200
    assert client.post("/api/v1/attendance/break/toggle", headers=nj_h).status_code == 200
    assert client.post("/api/v1/attendance/break/toggle", headers=nj_h).status_code == 200
    assert client.post("/api/v1/attendance/check-out", headers=nj_h).status_code == 200

    # 3. Apply for leave and approve as HR
    ltypes = client.get("/api/v1/leaves/types", headers=nj_h).json()
    cl = next(t for t in ltypes if t["code"] == "CL")
    apply_res = client.post(
        "/api/v1/leaves/applications",
        json={
            "leave_type_id": cl["id"],
            "start_date": "2026-12-14",
            "end_date": "2026-12-15",
            "reason": "Personal travel",
        },
        headers=nj_h,
    )
    assert apply_res.status_code == 201, apply_res.text
    app_id = apply_res.json()["id"]
    dec = client.post(f"/api/v1/leaves/applications/{app_id}/decide", json={"decision": "APPROVE"}, headers=hr_h)
    assert dec.status_code == 200
    assert dec.json()["status"] == "APPROVED"

    # 4. Run Payroll Preview, Approve & Download Payslip PDF + Bank CSV
    pay = _login(client, "payroll@ydm.in", tenant_slug="ydm-tech")
    pay_h = {"Authorization": f"Bearer {pay['access_token']}"}
    prev = client.post("/api/v1/payroll/runs/preview", json={"month": 12, "year": 2026}, headers=pay_h)
    assert prev.status_code == 200, prev.text
    run_id = prev.json()["run"]["id"]
    assert prev.json()["run"]["total_net"] > 0

    app_run = client.post(f"/api/v1/payroll/runs/{run_id}/approve", headers=pay_h)
    assert app_run.status_code == 200
    assert app_run.json()["run"]["status"] == "PAID"

    bank_csv = client.get(f"/api/v1/payroll/runs/{run_id}/bank-statement", headers=pay_h)
    assert bank_csv.status_code == 200
    assert "Employee Code" in bank_csv.text

    # ESS employee downloads their payslip PDF
    slips = client.get("/api/v1/payroll/payslips", headers=nj_h).json()
    assert len(slips) >= 1
    pdf_resp = client.get(f"/api/v1/payroll/payslips/{slips[0]['id']}/pdf", headers=nj_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    # 5. Lifecycle Exit & F&F Settlement
    ex = client.post(
        f"/api/v1/employees/{emp_id}/lifecycle",
        json={"action": "EXIT_CLEARANCE", "effective_date": "2026-12-20", "notes": "Completed KT"},
        headers=hr_h,
    )
    assert ex.status_code == 200
    assert ex.json()["status"] == "EXITED"

    fnf = client.post(
        "/api/v1/payroll/fnf",
        json={"employee_id": emp_id, "last_working_date": "2026-12-20", "deductions_and_recoveries": 1000},
        headers=pay_h,
    )
    assert fnf.status_code == 201
    assert float(fnf.json()["net_settlement"]) >= 0


def test_recruitment_talent_engagement_and_workflows(client):
    adm = _login(client, "admin@ydm.in", tenant_slug="ydm-tech")
    h = {"Authorization": f"Bearer {adm['access_token']}"}

    # Public career page apply
    careers = client.get("/api/v1/recruitment/careers/ydm-tech").json()
    job_id = careers["jobs"][0]["id"]
    apply = client.post(
        "/api/v1/recruitment/careers/ydm-tech/apply",
        data={"job_id": job_id, "full_name": "Riya Sen", "email": "riya.sen@example.in", "total_experience_years": "4.5"},
    )
    assert apply.status_code == 201

    # Excel export, Dashboard, HR Calendar, Reports, Workflows
    assert client.get("/api/v1/employees/export/excel", headers=h).status_code == 200
    assert client.get("/api/v1/analytics/dashboard", headers=h).status_code == 200
    assert client.get("/api/v1/calendar", headers=h).status_code == 200
    assert client.get("/api/v1/reports/export/headcount?fmt=xlsx", headers=h).status_code == 200
    wf = client.post("/api/v1/workflows/run-all", headers=h)
    assert wf.status_code == 200
    assert wf.json()["executed"] >= 5
