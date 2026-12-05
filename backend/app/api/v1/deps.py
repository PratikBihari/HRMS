from dataclasses import dataclass, field
from typing import Callable, List, Optional, Set

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import AuditLog, Employee, Permission, Role, RolePermission, User, UserRole, UserSession

bearer_scheme = HTTPBearer(auto_error=False)

SCOPE_RANK = {"SELF": 1, "TEAM": 2, "BRANCH": 3, "DEPARTMENT": 4, "ALL": 5}


@dataclass
class CurrentContext:
    user: User
    tenant_id: str
    session_id: str
    employee: Optional[Employee]
    roles: List[str] = field(default_factory=list)
    permissions: Set[str] = field(default_factory=set)
    data_scope: str = "SELF"
    department_scope_ids: Set[str] = field(default_factory=set)
    branch_scope_ids: Set[str] = field(default_factory=set)

    def has_permission(self, code: str) -> bool:
        return code in self.permissions or "platform:manage" in self.permissions


def _extract_token(request: Request, creds: Optional[HTTPAuthorizationCredentials]) -> Optional[str]:
    if creds and creds.credentials:
        return creds.credentials
    cookie_tok = request.cookies.get("ydm_access_token")
    if cookie_tok:
        return cookie_tok
    qp_tok = request.query_params.get("token")
    if qp_tok:
        return qp_tok
    return None


def get_current_context(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentContext:
    token = _extract_token(request, creds)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    try:
        payload = decode_access_token(token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    session_id = payload.get("sid")

    session = (
        db.query(UserSession)
        .filter(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked or expired")

    user = (
        db.query(User)
        .filter(User.id == user_id, User.tenant_id == tenant_id, User.deleted_at.is_(None))
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found")

    user_role_rows = db.query(UserRole).filter(UserRole.user_id == user.id, UserRole.tenant_id == tenant_id).all()
    role_ids = [ur.role_id for ur in user_role_rows]
    roles = db.query(Role).filter(Role.id.in_(role_ids)).all() if role_ids else []

    role_names = [r.name for r in roles]
    highest_scope = "SELF"
    for r in roles:
        if SCOPE_RANK.get(r.data_scope, 1) > SCOPE_RANK.get(highest_scope, 1):
            highest_scope = r.data_scope

    dept_scopes = {ur.department_scope_id for ur in user_role_rows if ur.department_scope_id}
    branch_scopes = {ur.branch_scope_id for ur in user_role_rows if ur.branch_scope_id}

    perm_rows = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id.in_(role_ids))
        .all()
        if role_ids
        else []
    )
    permissions = {row[0] for row in perm_rows}

    employee = (
        db.query(Employee)
        .filter(Employee.user_id == user.id, Employee.tenant_id == tenant_id, Employee.deleted_at.is_(None))
        .first()
    )

    return CurrentContext(
        user=user,
        tenant_id=tenant_id,
        session_id=session.id,
        employee=employee,
        roles=role_names,
        permissions=permissions,
        data_scope=highest_scope,
        department_scope_ids=dept_scopes,
        branch_scope_ids=branch_scopes,
    )


def require_permissions(*required: str) -> Callable[[CurrentContext], CurrentContext]:
    def dependency(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
        if "platform:manage" in ctx.permissions:
            return ctx
        missing = [p for p in required if p not in ctx.permissions]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission(s): {', '.join(missing)}",
            )
        return ctx

    return dependency


def get_scoped_employee_ids(db: Session, ctx: CurrentContext) -> Optional[List[str]]:
    """Returns None if scope is ALL, otherwise returns list of employee IDs visible to ctx."""
    if ctx.data_scope == "ALL":
        return None
    q = db.query(Employee.id).filter(Employee.tenant_id == ctx.tenant_id, Employee.deleted_at.is_(None))
    if ctx.data_scope == "DEPARTMENT":
        dept_ids = set(ctx.department_scope_ids)
        if ctx.employee and ctx.employee.department_id:
            dept_ids.add(ctx.employee.department_id)
        if dept_ids:
            q = q.filter(Employee.department_id.in_(dept_ids))
        elif ctx.employee:
            q = q.filter(Employee.id == ctx.employee.id)
        return [r[0] for r in q.all()]
    if ctx.data_scope == "BRANCH":
        branch_ids = set(ctx.branch_scope_ids)
        if ctx.employee and ctx.employee.branch_id:
            branch_ids.add(ctx.employee.branch_id)
        if branch_ids:
            q = q.filter(Employee.branch_id.in_(branch_ids))
        elif ctx.employee:
            q = q.filter(Employee.id == ctx.employee.id)
        return [r[0] for r in q.all()]
    if ctx.data_scope == "TEAM" and ctx.employee:
        q = q.filter((Employee.reporting_manager_id == ctx.employee.id) | (Employee.id == ctx.employee.id))
        return [r[0] for r in q.all()]
    if ctx.employee:
        return [ctx.employee.id]
    return []


def log_audit(
    db: Session,
    tenant_id: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[str] = None,
    actor_email: Optional[str] = None,
    ip_address: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            actor_email=actor_email,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            metadata_json=metadata or {},
        )
    )
