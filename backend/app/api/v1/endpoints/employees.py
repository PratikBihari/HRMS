import io
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel, EmailStr
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, get_scoped_employee_ids, log_audit, require_permissions
from app.core.database import get_db
from app.core.security import decrypt_pii, encrypt_pii, hash_password, mask_aadhaar, mask_account, mask_pan
from app.core.storage import storage_service
from app.models import (
    Branch,
    Department,
    Designation,
    Employee,
    EmployeeBankDetail,
    EmployeeEmploymentHistory,
    Organization,
    Role,
    SalaryStructure,
    User,
    UserRole,
)
from app.services.notification_service import send_notification_sync

router = APIRouter(prefix="/employees", tags=["Employee Management & Lifecycle"])


class BankDetailPayload(BaseModel):
    account_holder_name: str
    bank_name: str
    branch_name: Optional[str] = None
    account_number: str
    ifsc_code: str
    payment_mode: str = "NEFT"


class EmployeeCreate(BaseModel):
    first_name: str
    last_name: str
    work_email: EmailStr
    personal_email: Optional[EmailStr] = None
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    marital_status: Optional[str] = None
    blood_group: Optional[str] = None
    current_address: Optional[str] = None
    permanent_address: Optional[str] = None
    branch_id: Optional[str] = None
    department_id: Optional[str] = None
    designation_id: Optional[str] = None
    reporting_manager_id: Optional[str] = None
    employment_type: str = "FULL_TIME"
    lifecycle_stage: str = "ONBOARDING"
    date_of_joining: date
    probation_days: int = 180
    work_location: Optional[str] = None
    work_state: str = "Maharashtra"
    pan: Optional[str] = None
    aadhaar: Optional[str] = None
    uan_number: Optional[str] = None
    esi_number: Optional[str] = None
    tax_regime: str = "NEW"
    emergency_contacts: list = []
    education_records: list = []
    experience_records: list = []
    bank_details: Optional[BankDetailPayload] = None
    create_user_account: bool = True
    initial_password: str = "Welcome@2026!"
    ctc_annual: Optional[float] = None


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    personal_email: Optional[EmailStr] = None
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    marital_status: Optional[str] = None
    blood_group: Optional[str] = None
    current_address: Optional[str] = None
    permanent_address: Optional[str] = None
    branch_id: Optional[str] = None
    department_id: Optional[str] = None
    designation_id: Optional[str] = None
    reporting_manager_id: Optional[str] = None
    employment_type: Optional[str] = None
    work_location: Optional[str] = None
    work_state: Optional[str] = None
    pan: Optional[str] = None
    aadhaar: Optional[str] = None
    uan_number: Optional[str] = None
    esi_number: Optional[str] = None
    tax_regime: Optional[str] = None
    emergency_contacts: Optional[list] = None
    education_records: Optional[list] = None
    experience_records: Optional[list] = None


class LifecycleActionRequest(BaseModel):
    action: str  # CONFIRM, TRANSFER, PROMOTE, RESIGN, TERMINATE, EXIT_CLEARANCE
    effective_date: date
    new_department_id: Optional[str] = None
    new_designation_id: Optional[str] = None
    new_branch_id: Optional[str] = None
    exit_clearance: Optional[dict] = None
    notes: Optional[str] = None


class BulkUpdateRequest(BaseModel):
    employee_ids: List[str]
    department_id: Optional[str] = None
    branch_id: Optional[str] = None
    status: Optional[str] = None


def _serialize_employee(
    emp: Employee,
    dept_map: dict,
    desig_map: dict,
    branch_map: dict,
    bank: Optional[EmployeeBankDetail] = None,
    reveal_sensitive: bool = False,
) -> dict:
    pan_raw = decrypt_pii(emp.pan_enc)
    aadhaar_raw = decrypt_pii(emp.aadhaar_enc)
    data = {
        "id": emp.id,
        "user_id": emp.user_id,
        "employee_code": emp.employee_code,
        "first_name": emp.first_name,
        "last_name": emp.last_name,
        "full_name": f"{emp.first_name} {emp.last_name}",
        "work_email": emp.work_email,
        "personal_email": emp.personal_email,
        "phone": emp.phone,
        "date_of_birth": emp.date_of_birth,
        "gender": emp.gender,
        "marital_status": emp.marital_status,
        "blood_group": emp.blood_group,
        "current_address": emp.current_address,
        "permanent_address": emp.permanent_address,
        "profile_picture_url": emp.profile_picture_url,
        "branch_id": emp.branch_id,
        "branch_name": branch_map.get(emp.branch_id),
        "department_id": emp.department_id,
        "department_name": dept_map.get(emp.department_id),
        "designation_id": emp.designation_id,
        "designation_title": desig_map.get(emp.designation_id),
        "reporting_manager_id": emp.reporting_manager_id,
        "employment_type": emp.employment_type,
        "lifecycle_stage": emp.lifecycle_stage,
        "status": emp.status,
        "date_of_joining": emp.date_of_joining,
        "probation_end_date": emp.probation_end_date,
        "confirmation_date": emp.confirmation_date,
        "resignation_date": emp.resignation_date,
        "exit_date": emp.exit_date,
        "work_location": emp.work_location,
        "work_state": emp.work_state,
        "pan": pan_raw if reveal_sensitive else mask_pan(pan_raw),
        "aadhaar": aadhaar_raw if reveal_sensitive else mask_aadhaar(aadhaar_raw),
        "uan_number": emp.uan_number,
        "esi_number": emp.esi_number,
        "tax_regime": emp.tax_regime,
        "emergency_contacts": emp.emergency_contacts,
        "education_records": emp.education_records,
        "experience_records": emp.experience_records,
        "exit_clearance": emp.exit_clearance,
    }
    if bank:
        acc_raw = decrypt_pii(bank.account_number_enc)
        ifsc_raw = decrypt_pii(bank.ifsc_code_enc)
        data["bank_details"] = {
            "account_holder_name": bank.account_holder_name,
            "bank_name": bank.bank_name,
            "branch_name": bank.branch_name,
            "account_number": acc_raw if reveal_sensitive else mask_account(acc_raw),
            "ifsc_code": ifsc_raw if reveal_sensitive else (f"{ifsc_raw[:4]}XXXX" if ifsc_raw else None),
            "payment_mode": bank.payment_mode,
            "is_verified": bank.is_verified,
        }
    return data


def _maps(db: Session, tenant_id: str):
    depts = {d.id: d.name for d in db.query(Department).filter(Department.tenant_id == tenant_id).all()}
    desigs = {d.id: d.title for d in db.query(Designation).filter(Designation.tenant_id == tenant_id).all()}
    branches = {b.id: b.name for b in db.query(Branch).filter(Branch.tenant_id == tenant_id).all()}
    return depts, desigs, branches


@router.get("")
def list_employees(
    search: Optional[str] = None,
    department_id: Optional[str] = None,
    branch_id: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    ctx: CurrentContext = Depends(require_permissions("employees:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None))
    scoped_ids = get_scoped_employee_ids(db, ctx)
    if scoped_ids is not None:
        q = q.filter(Employee.id.in_(scoped_ids))

    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Employee.first_name.ilike(pat),
                Employee.last_name.ilike(pat),
                Employee.employee_code.ilike(pat),
                Employee.work_email.ilike(pat),
            )
        )
    if department_id:
        q = q.filter(Employee.department_id == department_id)
    if branch_id:
        q = q.filter(Employee.branch_id == branch_id)
    if status_filter:
        q = q.filter(Employee.status == status_filter)

    total = q.count()
    items = q.order_by(Employee.employee_code.asc()).offset((page - 1) * page_size).limit(page_size).all()
    depts, desigs, branches = _maps(db, ctx.tenant_id)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_employee(e, depts, desigs, branches, reveal_sensitive=False) for e in items],
    }


@router.get("/directory")
def employee_directory(
    search: Optional[str] = None,
    department_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None), Employee.status == "ACTIVE")
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(or_(Employee.first_name.ilike(pat), Employee.last_name.ilike(pat), Employee.work_email.ilike(pat)))
    if department_id:
        q = q.filter(Employee.department_id == department_id)
    depts, desigs, branches = _maps(db, ctx.tenant_id)
    return [
        {
            "id": e.id,
            "employee_code": e.employee_code,
            "full_name": f"{e.first_name} {e.last_name}",
            "work_email": e.work_email,
            "phone": e.phone,
            "department_name": depts.get(e.department_id),
            "designation_title": desigs.get(e.designation_id),
            "branch_name": branches.get(e.branch_id),
            "work_location": e.work_location,
            "profile_picture_url": e.profile_picture_url,
        }
        for e in q.order_by(Employee.first_name.asc()).all()
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, ctx: CurrentContext = Depends(require_permissions("employees:write")), db: Session = Depends(get_db)):
    if db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.work_email == payload.work_email.lower()).first():
        raise HTTPException(status_code=409, detail="Employee with this work email already exists")

    org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
    prefix = org.employee_code_prefix if org else "YDM"
    seq = (org.employee_code_seq + 1) if org else 1001
    if org:
        org.employee_code_seq = seq
    emp_code = f"{prefix}{seq}"

    user_id = None
    if payload.create_user_account:
        existing_u = db.query(User).filter(User.tenant_id == ctx.tenant_id, User.email == payload.work_email.lower()).first()
        if existing_u:
            user_id = existing_u.id
        else:
            u = User(
                tenant_id=ctx.tenant_id,
                email=payload.work_email.lower(),
                full_name=f"{payload.first_name} {payload.last_name}",
                password_hash=hash_password(payload.initial_password),
                is_active=True,
                is_verified=True,
            )
            db.add(u)
            db.flush()
            emp_role = db.query(Role).filter(Role.tenant_id == ctx.tenant_id, Role.name == "Employee").first()
            if emp_role:
                db.add(UserRole(tenant_id=ctx.tenant_id, user_id=u.id, role_id=emp_role.id))
            user_id = u.id

    from datetime import timedelta

    emp = Employee(
        tenant_id=ctx.tenant_id,
        user_id=user_id,
        employee_code=emp_code,
        first_name=payload.first_name,
        last_name=payload.last_name,
        work_email=payload.work_email.lower(),
        personal_email=payload.personal_email,
        phone=payload.phone,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        marital_status=payload.marital_status,
        blood_group=payload.blood_group,
        current_address=payload.current_address,
        permanent_address=payload.permanent_address,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
        reporting_manager_id=payload.reporting_manager_id,
        employment_type=payload.employment_type,
        lifecycle_stage=payload.lifecycle_stage,
        status="ACTIVE",
        date_of_joining=payload.date_of_joining,
        probation_end_date=payload.date_of_joining + timedelta(days=payload.probation_days),
        work_location=payload.work_location,
        work_state=payload.work_state,
        pan_enc=encrypt_pii(payload.pan) if payload.pan else None,
        aadhaar_enc=encrypt_pii(payload.aadhaar) if payload.aadhaar else None,
        uan_number=payload.uan_number,
        esi_number=payload.esi_number,
        tax_regime=payload.tax_regime,
        emergency_contacts=payload.emergency_contacts,
        education_records=payload.education_records,
        experience_records=payload.experience_records,
    )
    db.add(emp)
    db.flush()

    if payload.bank_details:
        db.add(
            EmployeeBankDetail(
                tenant_id=ctx.tenant_id,
                employee_id=emp.id,
                account_holder_name=payload.bank_details.account_holder_name,
                bank_name=payload.bank_details.bank_name,
                branch_name=payload.bank_details.branch_name,
                account_number_enc=encrypt_pii(payload.bank_details.account_number),
                ifsc_code_enc=encrypt_pii(payload.bank_details.ifsc_code),
                payment_mode=payload.bank_details.payment_mode,
            )
        )

    if payload.ctc_annual and payload.ctc_annual > 0:
        mg = round(payload.ctc_annual / 12.0, 2)
        basic = round(mg * 0.45, 2)
        hra = round(basic * 0.50, 2)
        conv = 1600.0
        special = max(0.0, round(mg - basic - hra - conv, 2))
        db.add(
            SalaryStructure(
                tenant_id=ctx.tenant_id,
                employee_id=emp.id,
                name="Initial Offer Structure",
                effective_from=payload.date_of_joining,
                ctc_annual=payload.ctc_annual,
                basic_monthly=basic,
                hra_monthly=hra,
                conveyance_monthly=conv,
                special_allowance_monthly=special,
            )
        )

    db.add(
        EmployeeEmploymentHistory(
            tenant_id=ctx.tenant_id,
            employee_id=emp.id,
            event_type="JOINED",
            effective_date=payload.date_of_joining,
            to_state={"employee_code": emp_code, "department_id": payload.department_id, "designation_id": payload.designation_id},
            notes="Employee record created",
            recorded_by=ctx.user.id,
        )
    )
    send_notification_sync(db, ctx.tenant_id, ctx.user.id, "New Employee Added", f"{emp.first_name} {emp.last_name} ({emp.employee_code}) onboarded.", category="EMPLOYEE", link=f"/employees")
    log_audit(db, ctx.tenant_id, "EMPLOYEE_CREATED", "employee", emp.id, ctx.user.id, ctx.user.email)
    db.commit()

    depts, desigs, branches = _maps(db, ctx.tenant_id)
    return _serialize_employee(emp, depts, desigs, branches)


@router.get("/export/excel")
def export_employees_excel(ctx: CurrentContext = Depends(require_permissions("employees:read")), db: Session = Depends(get_db)):
    emps = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).all()
    depts, desigs, branches = _maps(db, ctx.tenant_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Employees"
    ws.append(["Employee Code", "First Name", "Last Name", "Work Email", "Phone", "Department", "Designation", "Branch", "DOJ", "Status"])
    for e in emps:
        ws.append([
            e.employee_code,
            e.first_name,
            e.last_name,
            e.work_email,
            e.phone or "",
            depts.get(e.department_id, ""),
            desigs.get(e.designation_id, ""),
            branches.get(e.branch_id, ""),
            str(e.date_of_joining),
            e.status,
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=ydm_employees.xlsx"},
    )


@router.post("/import/excel")
async def import_employees_excel(
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(require_permissions("employees:write")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    wb = load_workbook(io.BytesIO(content))
    ws = wb.active
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
    prefix = org.employee_code_prefix if org else "YDM"
    seq = org.employee_code_seq if org else 1000

    imported = 0
    skipped = 0
    for row in rows:
        if not row or not row[0] or not row[2]:
            continue
        fn, ln, email = str(row[0]).strip(), str(row[1] or "-").strip(), str(row[2]).strip().lower()
        if db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.work_email == email).first():
            skipped += 1
            continue
        seq += 1
        emp = Employee(
            tenant_id=ctx.tenant_id,
            employee_code=f"{prefix}{seq}",
            first_name=fn,
            last_name=ln,
            work_email=email,
            phone=str(row[3]) if len(row) > 3 and row[3] else None,
            date_of_joining=date.today(),
            status="ACTIVE",
        )
        db.add(emp)
        imported += 1
    if org:
        org.employee_code_seq = seq
    log_audit(db, ctx.tenant_id, "EMPLOYEES_IMPORTED", "employee", None, ctx.user.id, ctx.user.email, metadata={"imported": imported, "skipped": skipped})
    db.commit()
    return {"imported": imported, "skipped": skipped}


@router.post("/bulk-update")
def bulk_update_employees(payload: BulkUpdateRequest, ctx: CurrentContext = Depends(require_permissions("employees:write")), db: Session = Depends(get_db)):
    emps = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.id.in_(payload.employee_ids)).all()
    for emp in emps:
        if payload.department_id:
            emp.department_id = payload.department_id
        if payload.branch_id:
            emp.branch_id = payload.branch_id
        if payload.status:
            emp.status = payload.status
    db.commit()
    return {"updated": len(emps)}


@router.get("/{employee_id}")
def get_employee(
    employee_id: str,
    reveal_sensitive: bool = False,
    ctx: CurrentContext = Depends(require_permissions("employees:read")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    scoped_ids = get_scoped_employee_ids(db, ctx)
    if scoped_ids is not None and emp.id not in scoped_ids:
        raise HTTPException(status_code=403, detail="Access denied outside your data scope")

    can_reveal = reveal_sensitive and (
        ctx.has_permission("employees:view_sensitive") or (ctx.employee and ctx.employee.id == emp.id)
    )
    if can_reveal:
        log_audit(db, ctx.tenant_id, "SENSITIVE_PII_VIEWED", "employee", emp.id, ctx.user.id, ctx.user.email)
        db.commit()

    bank = db.query(EmployeeBankDetail).filter(EmployeeBankDetail.employee_id == emp.id).first()
    history = (
        db.query(EmployeeEmploymentHistory)
        .filter(EmployeeEmploymentHistory.employee_id == emp.id)
        .order_by(EmployeeEmploymentHistory.effective_date.desc())
        .all()
    )
    depts, desigs, branches = _maps(db, ctx.tenant_id)
    res = _serialize_employee(emp, depts, desigs, branches, bank=bank, reveal_sensitive=can_reveal)
    res["employment_history"] = history
    return res


@router.patch("/{employee_id}")
def update_employee(
    employee_id: str,
    payload: EmployeeUpdate,
    ctx: CurrentContext = Depends(require_permissions("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    data = payload.model_dump(exclude_none=True)
    if "pan" in data:
        emp.pan_enc = encrypt_pii(data.pop("pan"))
    if "aadhaar" in data:
        emp.aadhaar_enc = encrypt_pii(data.pop("aadhaar"))
    for k, v in data.items():
        setattr(emp, k, v)
    log_audit(db, ctx.tenant_id, "EMPLOYEE_UPDATED", "employee", emp.id, ctx.user.id, ctx.user.email)
    db.commit()
    depts, desigs, branches = _maps(db, ctx.tenant_id)
    return _serialize_employee(emp, depts, desigs, branches)


@router.patch("/me/self")
def update_self_profile(
    phone: Optional[str] = None,
    current_address: Optional[str] = None,
    personal_email: Optional[EmailStr] = None,
    tax_regime: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if not ctx.employee:
        raise HTTPException(status_code=404, detail="No employee profile linked to user")
    if phone is not None:
        ctx.employee.phone = phone
    if current_address is not None:
        ctx.employee.current_address = current_address
    if personal_email is not None:
        ctx.employee.personal_email = personal_email
    if tax_regime in {"NEW", "OLD"}:
        ctx.employee.tax_regime = tax_regime
    db.commit()
    return {"message": "Self-service profile updated"}


@router.post("/{employee_id}/avatar")
async def upload_avatar(
    employee_id: str,
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.tenant_id == ctx.tenant_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if not ctx.has_permission("employees:write") and (not ctx.employee or ctx.employee.id != emp.id):
        raise HTTPException(status_code=403, detail="Not permitted")
    key, _, _ = await storage_service.save_upload(ctx.tenant_id, "avatars", file)
    emp.profile_picture_url = f"/api/v1/documents/file/{key}"
    db.commit()
    return {"profile_picture_url": emp.profile_picture_url}


@router.post("/{employee_id}/lifecycle")
def perform_lifecycle_action(
    employee_id: str,
    payload: LifecycleActionRequest,
    ctx: CurrentContext = Depends(require_permissions("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.tenant_id == ctx.tenant_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    from_state = {
        "department_id": emp.department_id,
        "designation_id": emp.designation_id,
        "branch_id": emp.branch_id,
        "lifecycle_stage": emp.lifecycle_stage,
        "status": emp.status,
    }
    act = payload.action.upper()
    if act == "CONFIRM":
        emp.confirmation_date = payload.effective_date
        emp.lifecycle_stage = "ACTIVE"
    elif act in {"TRANSFER", "PROMOTE"}:
        if payload.new_department_id:
            emp.department_id = payload.new_department_id
        if payload.new_designation_id:
            emp.designation_id = payload.new_designation_id
        if payload.new_branch_id:
            emp.branch_id = payload.new_branch_id
        emp.lifecycle_stage = "PROMOTED" if act == "PROMOTE" else "TRANSFERRED"
    elif act == "RESIGN":
        emp.resignation_date = payload.effective_date
        emp.lifecycle_stage = "RESIGNED"
    elif act == "TERMINATE":
        emp.exit_date = payload.effective_date
        emp.lifecycle_stage = "TERMINATED"
        emp.status = "EXITED"
    elif act == "EXIT_CLEARANCE":
        emp.exit_clearance = payload.exit_clearance or {"it": True, "finance": True, "hr": True}
        emp.exit_date = payload.effective_date
        emp.lifecycle_stage = "EXITED"
        emp.status = "EXITED"
    else:
        raise HTTPException(status_code=400, detail="Unsupported lifecycle action")

    db.add(
        EmployeeEmploymentHistory(
            tenant_id=ctx.tenant_id,
            employee_id=emp.id,
            event_type=act,
            effective_date=payload.effective_date,
            from_state=from_state,
            to_state={
                "department_id": emp.department_id,
                "designation_id": emp.designation_id,
                "branch_id": emp.branch_id,
                "lifecycle_stage": emp.lifecycle_stage,
                "status": emp.status,
            },
            notes=payload.notes,
            recorded_by=ctx.user.id,
        )
    )
    log_audit(db, ctx.tenant_id, f"EMPLOYEE_{act}", "employee", emp.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": f"Lifecycle action '{act}' applied", "lifecycle_stage": emp.lifecycle_stage, "status": emp.status}


@router.delete("/{employee_id}")
def soft_delete_employee(employee_id: str, ctx: CurrentContext = Depends(require_permissions("employees:write")), db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.tenant_id == ctx.tenant_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    emp.deleted_at = datetime.now(timezone.utc)
    emp.status = "INACTIVE"
    log_audit(db, ctx.tenant_id, "EMPLOYEE_DELETED", "employee", emp.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Employee archived"}
