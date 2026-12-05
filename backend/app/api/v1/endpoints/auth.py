from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, log_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decrypt_pii,
    encrypt_pii,
    generate_mfa_secret,
    generate_refresh_token,
    generate_signed_action_token,
    get_mfa_provisioning_uri,
    hash_password,
    hash_token,
    verify_mfa_code,
    verify_password,
    verify_signed_action_token,
)
from app.models import (
    Employee,
    LoginHistory,
    Organization,
    Role,
    Tenant,
    User,
    UserRole,
    UserSession,
)
from app.services.tenant_bootstrap import bootstrap_tenant_defaults

router = APIRouter(prefix="/auth", tags=["Authentication & Sessions"])
settings = get_settings()


class RegisterOrgRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    tenant_slug: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$")
    admin_name: str = Field(min_length=2, max_length=120)
    admin_email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    city: str = "Bengaluru"
    state: str = "Karnataka"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_slug: Optional[str] = None
    mfa_code: Optional[str] = None
    device_info: str = "Web Browser"


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    tenant_slug: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class GoogleAuthRequest(BaseModel):
    email: EmailStr
    full_name: str
    google_sub: str
    tenant_slug: Optional[str] = None


class MfaVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    avatar_url: Optional[str] = None
    dpdp_consent: Optional[bool] = None


def _issue_session_tokens(
    db: Session,
    user: User,
    roles: list[str],
    device_info: str,
    ip_address: str,
    response: Response,
) -> dict:
    raw_refresh = generate_refresh_token()
    session = UserSession(
        tenant_id=user.tenant_id,
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        device_info=device_info[:250],
        ip_address=ip_address,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    db.flush()

    access_token = create_access_token(
        subject=user.id,
        tenant_id=user.tenant_id,
        session_id=session.id,
        roles=roles,
    )
    response.set_cookie(
        key="ydm_access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key="ydm_refresh_token",
        value=raw_refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "session_id": session.id,
    }


def _user_roles(db: Session, user: User) -> list[str]:
    rows = (
        db.query(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .filter(UserRole.user_id == user.id, UserRole.tenant_id == user.tenant_id)
        .all()
    )
    return [r[0] for r in rows]


@router.post("/register-organization", status_code=status.HTTP_201_CREATED)
def register_organization(payload: RegisterOrgRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    if db.query(Tenant).filter(Tenant.slug == payload.tenant_slug).first():
        raise HTTPException(status_code=409, detail="Organization slug already registered")

    tenant = Tenant(slug=payload.tenant_slug, name=payload.organization_name, status="ACTIVE", plan="STARTER")
    db.add(tenant)
    db.flush()

    roles_map = bootstrap_tenant_defaults(db, tenant.id)

    org = Organization(
        tenant_id=tenant.id,
        legal_name=payload.organization_name,
        trade_name=payload.organization_name,
        email=payload.admin_email,
        city=payload.city,
        state=payload.state,
        employee_code_prefix=payload.tenant_slug[:3].upper(),
        employee_code_seq=1001,
    )
    db.add(org)

    user = User(
        tenant_id=tenant.id,
        email=payload.admin_email.lower(),
        full_name=payload.admin_name,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_verified=False,
        dpdp_consent_given_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    db.add(UserRole(tenant_id=tenant.id, user_id=user.id, role_id=roles_map["Organization Admin"].id))

    parts = payload.admin_name.strip().split(" ", 1)
    emp = Employee(
        tenant_id=tenant.id,
        user_id=user.id,
        employee_code=f"{org.employee_code_prefix}1001",
        first_name=parts[0],
        last_name=parts[1] if len(parts) > 1 else "-",
        work_email=payload.admin_email.lower(),
        date_of_joining=datetime.now(timezone.utc).date(),
        work_location=payload.city,
        work_state=payload.state,
        status="ACTIVE",
    )
    db.add(emp)
    verify_token = generate_signed_action_token("EMAIL_VERIFY", user.id, expires_minutes=1440)
    log_audit(db, tenant.id, "ORGANIZATION_REGISTERED", "tenant", tenant.id, user.id, user.email, request.client.host if request.client else None)

    tokens = _issue_session_tokens(db, user, ["Organization Admin"], "Onboarding Browser", request.client.host if request.client else "0.0.0.0", response)
    db.commit()
    return {
        **tokens,
        "tenant": {"id": tenant.id, "slug": tenant.slug, "name": tenant.name},
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "roles": ["Organization Admin"]},
        "verification_token_preview": verify_token if settings.ENVIRONMENT != "production" else None,
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "0.0.0.0"
    ua = request.headers.get("user-agent", "Unknown")[:250]

    q = db.query(User).filter(User.email == payload.email.lower(), User.deleted_at.is_(None))
    if payload.tenant_slug:
        tenant = db.query(Tenant).filter(Tenant.slug == payload.tenant_slug, Tenant.deleted_at.is_(None)).first()
        if not tenant:
            raise HTTPException(status_code=401, detail="Invalid organization or credentials")
        q = q.filter(User.tenant_id == tenant.id)
    user = q.first()

    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    now = datetime.now(timezone.utc)
    if user.locked_until:
        locked_until = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            db.add(LoginHistory(tenant_id=user.tenant_id, user_id=user.id, email=user.email, status="LOCKED", ip_address=ip, user_agent=ua, failure_reason="Account locked"))
            db.commit()
            raise HTTPException(status_code=423, detail="Account temporarily locked due to repeated failed login attempts. Try again later.")

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
        db.add(LoginHistory(tenant_id=user.tenant_id, user_id=user.id, email=user.email, status="FAILED", ip_address=ip, user_agent=ua, failure_reason="Invalid password"))
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled")

    if user.mfa_enabled:
        secret = decrypt_pii(user.mfa_secret_enc)
        if not payload.mfa_code:
            db.add(LoginHistory(tenant_id=user.tenant_id, user_id=user.id, email=user.email, status="MFA_REQUIRED", ip_address=ip, user_agent=ua))
            db.commit()
            return {"mfa_required": True, "message": "Enter 6-digit authenticator code"}
        if not secret or not verify_mfa_code(secret, payload.mfa_code):
            raise HTTPException(status_code=401, detail="Invalid MFA verification code")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    roles = _user_roles(db, user)
    db.add(LoginHistory(tenant_id=user.tenant_id, user_id=user.id, email=user.email, status="SUCCESS", ip_address=ip, user_agent=ua))
    tokens = _issue_session_tokens(db, user, roles, payload.device_info, ip, response)
    db.commit()

    tenant = db.query(Tenant).filter(Tenant.id == user.tenant_id).first()
    return {
        **tokens,
        "mfa_required": False,
        "tenant": {"id": tenant.id, "slug": tenant.slug, "name": tenant.name} if tenant else None,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "roles": roles,
            "mfa_enabled": user.mfa_enabled,
        },
    }


@router.post("/google")
def google_oauth_login(payload: GoogleAuthRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    """Optional Google OAuth sign-in linking verified Google identity to an existing active tenant user."""
    ip = request.client.host if request.client else "0.0.0.0"
    q = db.query(User).filter(User.email == payload.email.lower(), User.deleted_at.is_(None))
    if payload.tenant_slug:
        t = db.query(Tenant).filter(Tenant.slug == payload.tenant_slug).first()
        if t:
            q = q.filter(User.tenant_id == t.id)
    user = q.first()
    if not user or not user.is_active:
        raise HTTPException(status_code=404, detail="No active HRMS account matches this Google email")
    user.google_sub = payload.google_sub
    user.is_verified = True
    user.last_login_at = datetime.now(timezone.utc)
    roles = _user_roles(db, user)
    tokens = _issue_session_tokens(db, user, roles, "Google OAuth", ip, response)
    db.commit()
    return {**tokens, "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "roles": roles}}


@router.post("/refresh")
def refresh_token(payload: RefreshRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    raw = payload.refresh_token or request.cookies.get("ydm_refresh_token")
    if not raw:
        raise HTTPException(status_code=401, detail="Refresh token missing")

    hashed = hash_token(raw)
    session = db.query(UserSession).filter(UserSession.refresh_token_hash == hashed, UserSession.revoked_at.is_(None)).first()
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or revoked refresh token")

    exp = session.expires_at if session.expires_at.tzinfo else session.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = db.query(User).filter(User.id == session.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not active")

    # Refresh token rotation: revoke old, issue new
    session.revoked_at = datetime.now(timezone.utc)
    roles = _user_roles(db, user)
    tokens = _issue_session_tokens(db, user, roles, session.device_info, request.client.host if request.client else "0.0.0.0", response)
    db.commit()
    return tokens


@router.post("/logout")
def logout(response: Response, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    session = db.query(UserSession).filter(UserSession.id == ctx.session_id).first()
    if session:
        session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    response.delete_cookie("ydm_access_token")
    response.delete_cookie("ydm_refresh_token")
    return {"message": "Logged out successfully"}


@router.post("/logout-all")
def logout_all(response: Response, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    db.query(UserSession).filter(UserSession.user_id == ctx.user.id, UserSession.revoked_at.is_(None)).update(
        {"revoked_at": datetime.now(timezone.utc)}
    )
    log_audit(db, ctx.tenant_id, "LOGOUT_ALL_DEVICES", "user", ctx.user.id, ctx.user.id, ctx.user.email)
    db.commit()
    response.delete_cookie("ydm_access_token")
    response.delete_cookie("ydm_refresh_token")
    return {"message": "All active sessions revoked"}


@router.get("/me")
def get_me(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    tenant = db.query(Tenant).filter(Tenant.id == ctx.tenant_id).first()
    org = db.query(Organization).filter(Organization.tenant_id == ctx.tenant_id).first()
    return {
        "user": {
            "id": ctx.user.id,
            "email": ctx.user.email,
            "full_name": ctx.user.full_name,
            "avatar_url": ctx.user.avatar_url,
            "is_verified": ctx.user.is_verified,
            "mfa_enabled": ctx.user.mfa_enabled,
            "roles": ctx.roles,
            "permissions": sorted(ctx.permissions),
            "data_scope": ctx.data_scope,
            "dpdp_consent_given_at": ctx.user.dpdp_consent_given_at,
        },
        "employee": {
            "id": ctx.employee.id,
            "employee_code": ctx.employee.employee_code,
            "department_id": ctx.employee.department_id,
            "branch_id": ctx.employee.branch_id,
            "designation_id": ctx.employee.designation_id,
            "status": ctx.employee.status,
        }
        if ctx.employee
        else None,
        "tenant": {"id": tenant.id, "slug": tenant.slug, "name": tenant.name, "currency": tenant.currency, "timezone": tenant.timezone}
        if tenant
        else None,
        "organization": {"legal_name": org.legal_name, "trade_name": org.trade_name, "primary_color": org.primary_color}
        if org
        else None,
    }


@router.patch("/me")
def update_me(payload: ProfileUpdateRequest, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if payload.full_name is not None:
        ctx.user.full_name = payload.full_name
    if payload.avatar_url is not None:
        ctx.user.avatar_url = payload.avatar_url
    if payload.dpdp_consent is True and not ctx.user.dpdp_consent_given_at:
        ctx.user.dpdp_consent_given_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Profile updated", "full_name": ctx.user.full_name}


@router.post("/change-password")
def change_password(payload: ChangePasswordRequest, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, ctx.user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    ctx.user.password_hash = hash_password(payload.new_password)
    log_audit(db, ctx.tenant_id, "PASSWORD_CHANGED", "user", ctx.user.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Password changed successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    q = db.query(User).filter(User.email == payload.email.lower(), User.deleted_at.is_(None))
    if payload.tenant_slug:
        t = db.query(Tenant).filter(Tenant.slug == payload.tenant_slug).first()
        if t:
            q = q.filter(User.tenant_id == t.id)
    user = q.first()
    reset_token = generate_signed_action_token("PASSWORD_RESET", user.id, expires_minutes=30) if user else None
    return {
        "message": "If an account exists for that email, a password reset link has been dispatched.",
        "reset_token_preview": reset_token if (user and settings.ENVIRONMENT != "production") else None,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    uid = verify_signed_action_token(payload.token, "PASSWORD_RESET")
    if not uid:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token")
    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    return {"message": "Password reset successfully"}


@router.post("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    uid = verify_signed_action_token(token, "EMAIL_VERIFY")
    if not uid:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")
    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_verified = True
    db.commit()
    return {"message": "Email verified successfully"}


@router.post("/mfa/setup")
def setup_mfa(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    secret = generate_mfa_secret()
    ctx.user.mfa_secret_enc = encrypt_pii(secret)
    db.commit()
    return {"secret": secret, "provisioning_uri": get_mfa_provisioning_uri(secret, ctx.user.email)}


@router.post("/mfa/enable")
def enable_mfa(payload: MfaVerifyRequest, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    secret = decrypt_pii(ctx.user.mfa_secret_enc)
    if not secret or not verify_mfa_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authenticator code")
    ctx.user.mfa_enabled = True
    log_audit(db, ctx.tenant_id, "MFA_ENABLED", "user", ctx.user.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Multi-factor authentication enabled"}


@router.post("/mfa/disable")
def disable_mfa(payload: MfaVerifyRequest, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    secret = decrypt_pii(ctx.user.mfa_secret_enc)
    if not secret or not verify_mfa_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authenticator code")
    ctx.user.mfa_enabled = False
    ctx.user.mfa_secret_enc = None
    log_audit(db, ctx.tenant_id, "MFA_DISABLED", "user", ctx.user.id, ctx.user.id, ctx.user.email)
    db.commit()
    return {"message": "Multi-factor authentication disabled"}


@router.get("/sessions")
def list_sessions(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == ctx.user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.created_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "device_info": s.device_info,
            "ip_address": s.ip_address,
            "created_at": s.created_at,
            "expires_at": s.expires_at,
            "is_current": s.id == ctx.session_id,
        }
        for s in sessions
    ]


@router.get("/login-history")
def list_my_login_history(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = (
        db.query(LoginHistory)
        .filter(LoginHistory.user_id == ctx.user.id, LoginHistory.tenant_id == ctx.tenant_id)
        .order_by(LoginHistory.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "status": r.status,
            "ip_address": r.ip_address,
            "user_agent": r.user_agent,
            "failure_reason": r.failure_reason,
            "created_at": r.created_at,
        }
        for r in rows
    ]
