from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, log_audit, require_permissions
from app.core.database import get_db
from app.core.security import hash_password
from app.models import (
    AuditLog,
    Branch,
    BusinessUnit,
    Department,
    Designation,
    Employee,
    Invoice,
    LoginHistory,
    Organization,
    Permission,
    Role,
    RolePermission,
    Subscription,
    SystemSetting,
    Tenant,
    User,
    UserRole,
)

router = APIRouter(prefix="/organization", tags=["Organization, RBAC & Settings"])


class OrgUpdateRequest(BaseModel):
    legal_name: Optional[str] = None
    trade_name: Optional[str] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    gstin: Optional[str] = None
    pan: Optional[str] = None
    tan: Optional[str] = None
    pf_establishment_code: Optional[str] = None
    esi_code: Optional[str] = None
    primary_color: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    employee_code_prefix: Optional[str] = None


class BranchCreate(BaseModel):
    name: str
    code: str
    city: str
    state: str
    address: Optional[str] = None
    is_headquarters: bool = False
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    geo_radius_meters: int = 250


class BusinessUnitCreate(BaseModel):
    name: str
    code: str
    description: Optional[str] = None


class DepartmentCreate(BaseModel):
    name: str
    code: str
    business_unit_id: Optional[str] = None
    parent_department_id: Optional[str] = None
    head_employee_id: Optional[str] = None
    cost_center: Optional[str] = None
    description: Optional[str] = None


class DesignationCreate(BaseModel):
    title: str
    code: str
    grade: Optional[str] = None
    level: int = 1
    department_id: Optional[str] = None
    description: Optional[str] = None


class RoleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: Optional[str] = None
    data_scope: str = "SELF"
    permission_codes: List[str] = []


class UserCreateRequest(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=8)
    role_ids: List[str] = []


class UserRoleAssignRequest(BaseModel):
    role_ids: List[str]
    department_scope_id: Optional[str] = None
    branch_scope_id: Optional[str] = None


class SettingUpdateRequest(BaseModel):
    category: str
    key: str
    value_json: dict


@router.get("/profile")
def get_org_profile(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
    tenant = db.query(Tenant).filter(Tenant.id == ctx.tenant_id).first()
    emp_count = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).count()
    return {"tenant": tenant, "organization": org, "employee_strength": emp_count}


@router.patch("/profile")
def update_org_profile(payload: OrgUpdateRequest, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(org, k, v)
    log_audit(db, ctx.tenant_id, "ORG_UPDATED", "organization", org.id, ctx.user.id, ctx.user.email)
    db.commit()
    return org


@router.get("/branches")
def list_branches(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    return db.query(Branch).filter(Branch.tenant_id == ctx.tenant_id, Branch.deleted_at.is_(None)).all()


@router.post("/branches", status_code=status.HTTP_201_CREATED)
def create_branch(payload: BranchCreate, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    branch = Branch(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(branch)
    db.commit()
    db.refresh(branch)
    return branch


@router.delete("/branches/{branch_id}")
def delete_branch(branch_id: str, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    b = db.query(Branch).filter(Branch.id == branch_id, Branch.tenant_id == ctx.tenant_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Branch not found")
    b.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Branch deleted"}


@router.get("/business-units")
def list_business_units(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    return db.query(BusinessUnit).filter(BusinessUnit.tenant_id == ctx.tenant_id, BusinessUnit.deleted_at.is_(None)).all()


@router.post("/business-units", status_code=status.HTTP_201_CREATED)
def create_business_unit(payload: BusinessUnitCreate, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    bu = BusinessUnit(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(bu)
    db.commit()
    db.refresh(bu)
    return bu


@router.get("/departments")
def list_departments(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    depts = db.query(Department).filter(Department.tenant_id == ctx.tenant_id, Department.deleted_at.is_(None)).all()
    result = []
    for d in depts:
        cnt = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.department_id == d.id, Employee.deleted_at.is_(None)).count()
        result.append(
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "business_unit_id": d.business_unit_id,
                "parent_department_id": d.parent_department_id,
                "head_employee_id": d.head_employee_id,
                "cost_center": d.cost_center,
                "description": d.description,
                "employee_count": cnt,
            }
        )
    return result


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    dept = Department(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/departments/{dept_id}")
def delete_department(dept_id: str, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    d = db.query(Department).filter(Department.id == dept_id, Department.tenant_id == ctx.tenant_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Department not found")
    d.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Department deleted"}


@router.get("/designations")
def list_designations(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    return db.query(Designation).filter(Designation.tenant_id == ctx.tenant_id, Designation.deleted_at.is_(None)).order_by(Designation.level.desc()).all()


@router.post("/designations", status_code=status.HTTP_201_CREATED)
def create_designation(payload: DesignationCreate, ctx: CurrentContext = Depends(require_permissions("organization:write")), db: Session = Depends(get_db)):
    des = Designation(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(des)
    db.commit()
    db.refresh(des)
    return des


@router.get("/hierarchy")
def get_org_hierarchy(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    emps = db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None)).all()
    desig_map = {d.id: d.title for d in db.query(Designation).filter(Designation.tenant_id == ctx.tenant_id).all()}
    dept_map = {d.id: d.name for d in db.query(Department).filter(Department.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": e.id,
            "employee_code": e.employee_code,
            "name": f"{e.first_name} {e.last_name}",
            "designation": desig_map.get(e.designation_id, "Member"),
            "department": dept_map.get(e.department_id, "General"),
            "reporting_manager_id": e.reporting_manager_id,
        }
        for e in emps
    ]


@router.get("/roles")
def list_roles_and_permissions(ctx: CurrentContext = Depends(require_permissions("users:read")), db: Session = Depends(get_db)):
    roles = db.query(Role).filter(Role.tenant_id == ctx.tenant_id).all()
    all_perms = db.query(Permission).order_by(Permission.module, Permission.code).all()
    out_roles = []
    for r in roles:
        codes = [
            row[0]
            for row in db.query(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .filter(RolePermission.role_id == r.id)
            .all()
        ]
        out_roles.append(
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "data_scope": r.data_scope,
                "is_system": r.is_system,
                "permissions": codes,
            }
        )
    return {"roles": out_roles, "permission_catalog": [{"code": p.code, "module": p.module, "description": p.description} for p in all_perms]}


@router.post("/roles", status_code=status.HTTP_201_CREATED)
def create_role(payload: RoleCreateRequest, ctx: CurrentContext = Depends(require_permissions("roles:manage")), db: Session = Depends(get_db)):
    if db.query(Role).filter(Role.tenant_id == ctx.tenant_id, Role.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Role already exists")
    role = Role(tenant_id=ctx.tenant_id, name=payload.name, description=payload.description, data_scope=payload.data_scope, is_system=False)
    db.add(role)
    db.flush()
    perms = db.query(Permission).filter(Permission.code.in_(payload.permission_codes)).all()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))
    log_audit(db, ctx.tenant_id, "ROLE_CREATED", "role", role.id, ctx.user.id, ctx.user.email, metadata={"name": role.name})
    db.commit()
    return {"id": role.id, "name": role.name, "data_scope": role.data_scope, "permissions": [p.code for p in perms]}


@router.put("/roles/{role_id}")
def update_role_permissions(role_id: str, payload: RoleCreateRequest, ctx: CurrentContext = Depends(require_permissions("roles:manage")), db: Session = Depends(get_db)):
    role = db.query(Role).filter(Role.id == role_id, Role.tenant_id == ctx.tenant_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    role.description = payload.description
    role.data_scope = payload.data_scope
    db.query(RolePermission).filter(RolePermission.role_id == role.id).delete()
    perms = db.query(Permission).filter(Permission.code.in_(payload.permission_codes)).all()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))
    log_audit(db, ctx.tenant_id, "ROLE_UPDATED", "role", role.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"id": role.id, "name": role.name, "permissions": [p.code for p in perms]}


@router.get("/users")
def list_users(ctx: CurrentContext = Depends(require_permissions("users:read")), db: Session = Depends(get_db)):
    users = db.query(User).filter(User.tenant_id == ctx.tenant_id, User.deleted_at.is_(None)).all()
    out = []
    for u in users:
        rnames = [
            row[0]
            for row in db.query(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .filter(UserRole.user_id == u.id)
            .all()
        ]
        out.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "is_active": u.is_active,
                "is_verified": u.is_verified,
                "mfa_enabled": u.mfa_enabled,
                "last_login_at": u.last_login_at,
                "roles": rnames,
            }
        )
    return out


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreateRequest, ctx: CurrentContext = Depends(require_permissions("users:write")), db: Session = Depends(get_db)):
    if db.query(User).filter(User.tenant_id == ctx.tenant_id, User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists in tenant")
    u = User(
        tenant_id=ctx.tenant_id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_verified=True,
    )
    db.add(u)
    db.flush()
    for rid in payload.role_ids:
        if db.query(Role).filter(Role.id == rid, Role.tenant_id == ctx.tenant_id).first():
            db.add(UserRole(tenant_id=ctx.tenant_id, user_id=u.id, role_id=rid))
    log_audit(db, ctx.tenant_id, "USER_CREATED", "user", u.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"id": u.id, "email": u.email, "full_name": u.full_name}


@router.put("/users/{user_id}/roles")
def assign_user_roles(user_id: str, payload: UserRoleAssignRequest, ctx: CurrentContext = Depends(require_permissions("users:write")), db: Session = Depends(get_db)):
    u = db.query(User).filter(User.id == user_id, User.tenant_id == ctx.tenant_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    db.query(UserRole).filter(UserRole.user_id == u.id, UserRole.tenant_id == ctx.tenant_id).delete()
    for rid in payload.role_ids:
        if db.query(Role).filter(Role.id == rid, Role.tenant_id == ctx.tenant_id).first():
            db.add(
                UserRole(
                    tenant_id=ctx.tenant_id,
                    user_id=u.id,
                    role_id=rid,
                    department_scope_id=payload.department_scope_id,
                    branch_scope_id=payload.branch_scope_id,
                )
            )
    log_audit(db, ctx.tenant_id, "USER_ROLES_UPDATED", "user", u.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Roles updated"}


@router.get("/settings")
def get_settings_list(ctx: CurrentContext = Depends(require_permissions("organization:read")), db: Session = Depends(get_db)):
    rows = db.query(SystemSetting).filter(SystemSetting.tenant_id == ctx.tenant_id).all()
    return [{"id": r.id, "category": r.category, "key": r.key, "value_json": {} if r.is_secret else r.value_json} for r in rows]


@router.put("/settings")
def upsert_setting(payload: SettingUpdateRequest, ctx: CurrentContext = Depends(require_permissions("settings:manage")), db: Session = Depends(get_db)):
    row = (
        db.query(SystemSetting)
        .filter(SystemSetting.tenant_id == ctx.tenant_id, SystemSetting.category == payload.category, SystemSetting.key == payload.key)
        .first()
    )
    if not row:
        row = SystemSetting(tenant_id=ctx.tenant_id, category=payload.category, key=payload.key, value_json=payload.value_json)
        db.add(row)
    else:
        row.value_json = payload.value_json
    log_audit(db, ctx.tenant_id, "SETTING_UPDATED", "system_setting", f"{payload.category}.{payload.key}", ctx.user.id, ctx.user.email)
    db.commit()
    return {"category": row.category, "key": row.key, "value_json": row.value_json}


@router.get("/subscription")
def get_subscription(ctx: CurrentContext = Depends(require_permissions("settings:manage")), db: Session = Depends(get_db)):
    sub = db.query(Subscription).filter(Subscription.tenant_id == ctx.tenant_id).first()
    invs = db.query(Invoice).filter(Invoice.tenant_id == ctx.tenant_id).all()
    return {"subscription": sub, "invoices": invs}


@router.get("/audit-logs")
def list_audit_logs(limit: int = 100, ctx: CurrentContext = Depends(require_permissions("audit:read")), db: Session = Depends(get_db)):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.tenant_id == ctx.tenant_id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 500))
        .all()
    )
    logins = (
        db.query(LoginHistory)
        .filter(LoginHistory.tenant_id == ctx.tenant_id)
        .order_by(LoginHistory.created_at.desc())
        .limit(100)
        .all()
    )
    return {"audit_logs": logs, "login_history": logins}


@router.get("/tenants")
def list_platform_tenants(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if "platform:manage" in ctx.permissions:
        tenants = db.query(Tenant).filter(Tenant.deleted_at.is_(None)).all()
    else:
        tenants = db.query(Tenant).filter(Tenant.id == ctx.tenant_id, Tenant.deleted_at.is_(None)).all()
    return [{"id": t.id, "slug": t.slug, "name": t.name, "plan": t.plan, "status": t.status} for t in tenants]
