from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, get_current_context, get_scoped_employee_ids, log_audit, require_permissions
from app.core.database import get_db
from app.core.storage import storage_service
from app.models import (
    Asset,
    AssetAssignment,
    Employee,
    EmployeeDocument,
    Goal,
    PerformanceCycle,
    PerformanceReview,
    Reimbursement,
    TrainingEnrollment,
    TrainingProgram,
)
from app.services.notification_service import send_notification_sync

router = APIRouter(tags=["Performance, Expenses, Assets, Documents & Training"])


# --- Performance Management ---
class CycleCreate(BaseModel):
    name: str
    cycle_type: str = "ANNUAL"
    start_date: date
    end_date: date


class GoalCreate(BaseModel):
    employee_id: Optional[str] = None
    cycle_id: Optional[str] = None
    title: str
    goal_type: str = "OKR"
    description: Optional[str] = None
    weightage: int = 25
    target_value: Optional[str] = None
    due_date: Optional[date] = None


class GoalProgressUpdate(BaseModel):
    progress_percent: int
    current_value: Optional[str] = None
    status: Optional[str] = None


class ReviewUpdate(BaseModel):
    self_rating: Optional[float] = None
    self_assessment: Optional[str] = None
    manager_rating: Optional[float] = None
    manager_feedback: Optional[str] = None
    peer_comment: Optional[str] = None
    final_rating: Optional[float] = None
    pip_recommended: Optional[bool] = None
    promotion_recommended: Optional[bool] = None
    appraisal_percent: Optional[float] = None


@router.get("/performance/cycles")
def list_perf_cycles(ctx: CurrentContext = Depends(require_permissions("performance:read")), db: Session = Depends(get_db)):
    return db.query(PerformanceCycle).filter(PerformanceCycle.tenant_id == ctx.tenant_id).all()


@router.post("/performance/cycles", status_code=status.HTTP_201_CREATED)
def create_perf_cycle(payload: CycleCreate, ctx: CurrentContext = Depends(require_permissions("performance:write")), db: Session = Depends(get_db)):
    c = PerformanceCycle(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.get("/performance/goals")
def list_goals(ctx: CurrentContext = Depends(require_permissions("performance:read")), db: Session = Depends(get_db)):
    q = db.query(Goal).filter(Goal.tenant_id == ctx.tenant_id)
    scoped = get_scoped_employee_ids(db, ctx)
    if scoped is not None:
        q = q.filter(Goal.employee_id.in_(scoped))
    rows = q.all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": g.id,
            "employee_id": g.employee_id,
            "employee_name": emp_map.get(g.employee_id, ""),
            "cycle_id": g.cycle_id,
            "title": g.title,
            "goal_type": g.goal_type,
            "description": g.description,
            "weightage": g.weightage,
            "progress_percent": g.progress_percent,
            "target_value": g.target_value,
            "current_value": g.current_value,
            "due_date": g.due_date,
            "status": g.status,
        }
        for g in rows
    ]


@router.post("/performance/goals", status_code=status.HTTP_201_CREATED)
def create_goal(payload: GoalCreate, ctx: CurrentContext = Depends(require_permissions("performance:write")), db: Session = Depends(get_db)):
    target_emp_id = payload.employee_id or (ctx.employee.id if ctx.employee else None)
    if not target_emp_id:
        raise HTTPException(status_code=400, detail="Employee ID required")
    g = Goal(
        tenant_id=ctx.tenant_id,
        employee_id=target_emp_id,
        cycle_id=payload.cycle_id,
        title=payload.title,
        goal_type=payload.goal_type,
        description=payload.description,
        weightage=payload.weightage,
        target_value=payload.target_value,
        due_date=payload.due_date,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


@router.patch("/performance/goals/{goal_id}")
def update_goal_progress(goal_id: str, payload: GoalProgressUpdate, ctx: CurrentContext = Depends(require_permissions("performance:write")), db: Session = Depends(get_db)):
    g = db.query(Goal).filter(Goal.id == goal_id, Goal.tenant_id == ctx.tenant_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Goal not found")
    g.progress_percent = max(0, min(100, payload.progress_percent))
    if payload.current_value is not None:
        g.current_value = payload.current_value
    if payload.status:
        g.status = payload.status
    elif g.progress_percent == 100:
        g.status = "COMPLETED"
    db.commit()
    return g


@router.get("/performance/reviews")
def list_reviews(ctx: CurrentContext = Depends(require_permissions("performance:read")), db: Session = Depends(get_db)):
    q = db.query(PerformanceReview).filter(PerformanceReview.tenant_id == ctx.tenant_id)
    scoped = get_scoped_employee_ids(db, ctx)
    if scoped is not None:
        q = q.filter(PerformanceReview.employee_id.in_(scoped))
    rows = q.all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": r.id,
            "cycle_id": r.cycle_id,
            "employee_id": r.employee_id,
            "employee_name": emp_map.get(r.employee_id, ""),
            "self_rating": float(r.self_rating) if r.self_rating else None,
            "self_assessment": r.self_assessment,
            "manager_rating": float(r.manager_rating) if r.manager_rating else None,
            "manager_feedback": r.manager_feedback,
            "peer_feedback_json": r.peer_feedback_json,
            "final_rating": float(r.final_rating) if r.final_rating else None,
            "pip_recommended": r.pip_recommended,
            "promotion_recommended": r.promotion_recommended,
            "appraisal_percent": float(r.appraisal_percent) if r.appraisal_percent else None,
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/performance/reviews", status_code=status.HTTP_201_CREATED)
def initiate_review(cycle_id: str, employee_id: str, ctx: CurrentContext = Depends(require_permissions("performance:write")), db: Session = Depends(get_db)):
    rev = PerformanceReview(tenant_id=ctx.tenant_id, cycle_id=cycle_id, employee_id=employee_id, reviewer_id=ctx.employee.id if ctx.employee else None)
    db.add(rev)
    db.commit()
    db.refresh(rev)
    return rev


@router.patch("/performance/reviews/{review_id}")
def update_review(review_id: str, payload: ReviewUpdate, ctx: CurrentContext = Depends(require_permissions("performance:write")), db: Session = Depends(get_db)):
    rev = db.query(PerformanceReview).filter(PerformanceReview.id == review_id, PerformanceReview.tenant_id == ctx.tenant_id).first()
    if not rev:
        raise HTTPException(status_code=404, detail="Review not found")
    if payload.self_rating is not None:
        rev.self_rating = payload.self_rating
        rev.self_assessment = payload.self_assessment
        rev.status = "PENDING_MANAGER"
    if payload.manager_rating is not None:
        rev.manager_rating = payload.manager_rating
        rev.manager_feedback = payload.manager_feedback
        rev.final_rating = payload.final_rating or payload.manager_rating
        rev.status = "COMPLETED"
    if payload.peer_comment:
        peers = list(rev.peer_feedback_json or [])
        peers.append({"author": ctx.user.full_name, "comment": payload.peer_comment, "at": datetime.now(timezone.utc).isoformat()})
        rev.peer_feedback_json = peers
    if payload.pip_recommended is not None:
        rev.pip_recommended = payload.pip_recommended
    if payload.promotion_recommended is not None:
        rev.promotion_recommended = payload.promotion_recommended
    if payload.appraisal_percent is not None:
        rev.appraisal_percent = payload.appraisal_percent
    db.commit()
    return rev


# --- Expenses & Reimbursements ---
class ExpenseCreate(BaseModel):
    category: str
    title: str
    expense_date: date
    amount_inr: float
    description: Optional[str] = None


@router.get("/expenses")
def list_expenses(ctx: CurrentContext = Depends(require_permissions("expenses:read")), db: Session = Depends(get_db)):
    q = db.query(Reimbursement).filter(Reimbursement.tenant_id == ctx.tenant_id)
    scoped = get_scoped_employee_ids(db, ctx)
    if scoped is not None:
        q = q.filter(Reimbursement.employee_id.in_(scoped))
    rows = q.order_by(Reimbursement.expense_date.desc()).all()
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_name": emp_map.get(r.employee_id, ""),
            "category": r.category,
            "title": r.title,
            "expense_date": r.expense_date,
            "amount_inr": float(r.amount_inr),
            "description": r.description,
            "status": r.status,
            "payment_reference": r.payment_reference,
            "has_receipt": bool(r.receipt_file_key),
        }
        for r in rows
    ]


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def submit_expense(payload: ExpenseCreate, ctx: CurrentContext = Depends(require_permissions("expenses:write")), db: Session = Depends(get_db)):
    if not ctx.employee:
        raise HTTPException(status_code=400, detail="Employee profile required")
    r = Reimbursement(tenant_id=ctx.tenant_id, employee_id=ctx.employee.id, **payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


@router.post("/expenses/{expense_id}/{decision}")
def decide_expense(expense_id: str, decision: str, ctx: CurrentContext = Depends(require_permissions("expenses:approve")), db: Session = Depends(get_db)):
    r = db.query(Reimbursement).filter(Reimbursement.id == expense_id, Reimbursement.tenant_id == ctx.tenant_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Expense claim not found")
    dec = decision.lower()
    if dec == "approve":
        r.status = "APPROVED"
        r.approved_by = ctx.user.id
    elif dec == "reject":
        r.status = "REJECTED"
        r.approved_by = ctx.user.id
    elif dec == "pay":
        r.status = "PAID"
        r.payment_reference = f"NEFT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    else:
        raise HTTPException(status_code=400, detail="Unsupported action")
    emp = db.query(Employee).filter(Employee.id == r.employee_id).first()
    if emp and emp.user_id:
        send_notification_sync(db, ctx.tenant_id, emp.user_id, f"Expense {r.status}", f"Your claim '{r.title}' (INR {float(r.amount_inr):,.2f}) is now {r.status}.", category="EXPENSE", link="/expenses")
    db.commit()
    return r


# --- Assets Management ---
class AssetCreate(BaseModel):
    asset_tag: str
    name: str
    category: str
    brand_model: Optional[str] = None
    serial_number: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost_inr: Optional[float] = None
    condition: str = "GOOD"
    notes: Optional[str] = None


class AssetAssignRequest(BaseModel):
    employee_id: str
    assigned_date: date
    notes: Optional[str] = None


@router.get("/assets")
def list_assets(ctx: CurrentContext = Depends(require_permissions("assets:read")), db: Session = Depends(get_db)):
    q = db.query(Asset).filter(Asset.tenant_id == ctx.tenant_id, Asset.deleted_at.is_(None))
    assets = q.all()
    active_assigns = {
        a.asset_id: a
        for a in db.query(AssetAssignment).filter(AssetAssignment.tenant_id == ctx.tenant_id, AssetAssignment.returned_date.is_(None)).all()
    }
    emp_map = {e.id: f"{e.first_name} {e.last_name}" for e in db.query(Employee).filter(Employee.tenant_id == ctx.tenant_id).all()}

    res = []
    for ast in assets:
        assign = active_assigns.get(ast.id)
        if ctx.data_scope == "SELF" and ctx.employee:
            if not assign or assign.employee_id != ctx.employee.id:
                continue
        res.append(
            {
                "id": ast.id,
                "asset_tag": ast.asset_tag,
                "name": ast.name,
                "category": ast.category,
                "brand_model": ast.brand_model,
                "serial_number": ast.serial_number,
                "purchase_date": ast.purchase_date,
                "purchase_cost_inr": float(ast.purchase_cost_inr) if ast.purchase_cost_inr else None,
                "condition": ast.condition,
                "status": ast.status,
                "assigned_to_employee_id": assign.employee_id if assign else None,
                "assigned_to_name": emp_map.get(assign.employee_id) if assign else None,
                "assigned_date": assign.assigned_date if assign else None,
            }
        )
    return res


@router.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, ctx: CurrentContext = Depends(require_permissions("assets:write")), db: Session = Depends(get_db)):
    ast = Asset(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(ast)
    db.commit()
    db.refresh(ast)
    return ast


@router.post("/assets/{asset_id}/assign")
def assign_asset(asset_id: str, payload: AssetAssignRequest, ctx: CurrentContext = Depends(require_permissions("assets:write")), db: Session = Depends(get_db)):
    ast = db.query(Asset).filter(Asset.id == asset_id, Asset.tenant_id == ctx.tenant_id).first()
    if not ast:
        raise HTTPException(status_code=404, detail="Asset not found")
    db.query(AssetAssignment).filter(AssetAssignment.asset_id == ast.id, AssetAssignment.returned_date.is_(None)).update(
        {"returned_date": payload.assigned_date}
    )
    assign = AssetAssignment(tenant_id=ctx.tenant_id, asset_id=ast.id, employee_id=payload.employee_id, assigned_date=payload.assigned_date, condition_on_issue=ast.condition, notes=payload.notes)
    ast.status = "ASSIGNED"
    db.add(assign)
    db.commit()
    return {"message": "Asset allocated", "asset_id": ast.id, "employee_id": payload.employee_id}


@router.post("/assets/{asset_id}/return")
def return_asset(asset_id: str, condition: str = "GOOD", ctx: CurrentContext = Depends(require_permissions("assets:write")), db: Session = Depends(get_db)):
    ast = db.query(Asset).filter(Asset.id == asset_id, Asset.tenant_id == ctx.tenant_id).first()
    if not ast:
        raise HTTPException(status_code=404, detail="Asset not found")
    assign = db.query(AssetAssignment).filter(AssetAssignment.asset_id == ast.id, AssetAssignment.returned_date.is_(None)).first()
    if assign:
        assign.returned_date = date.today()
        assign.condition_on_return = condition
    ast.condition = condition
    ast.status = "MAINTENANCE" if condition == "NEEDS_REPAIR" else "AVAILABLE"
    db.commit()
    return {"message": "Asset returned", "status": ast.status}


# --- Document Management ---
@router.get("/documents")
def list_documents(ctx: CurrentContext = Depends(require_permissions("documents:read")), db: Session = Depends(get_db)):
    q = db.query(EmployeeDocument).filter(EmployeeDocument.tenant_id == ctx.tenant_id, EmployeeDocument.deleted_at.is_(None))
    if ctx.data_scope == "SELF" and ctx.employee:
        q = q.filter((EmployeeDocument.employee_id == ctx.employee.id) | (EmployeeDocument.is_company_policy.is_(True)))
    docs = q.order_by(EmployeeDocument.created_at.desc()).all()
    today = date.today()
    warn_cutoff = today + timedelta(days=30)
    return [
        {
            "id": d.id,
            "employee_id": d.employee_id,
            "category": d.category,
            "title": d.title,
            "file_name": d.file_name,
            "file_size_bytes": d.file_size_bytes,
            "version": d.version,
            "expiry_date": d.expiry_date,
            "expiring_soon": bool(d.expiry_date and d.expiry_date <= warn_cutoff),
            "is_company_policy": d.is_company_policy,
            "is_confidential": d.is_confidential,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    title: str = Form(...),
    category: str = Form("GENERAL"),
    employee_id: Optional[str] = Form(None),
    expiry_date: Optional[date] = Form(None),
    is_company_policy: bool = Form(False),
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(require_permissions("documents:write")),
    db: Session = Depends(get_db),
):
    target_emp_id = employee_id or (None if is_company_policy else (ctx.employee.id if ctx.employee else None))
    existing_v = (
        db.query(EmployeeDocument)
        .filter(EmployeeDocument.tenant_id == ctx.tenant_id, EmployeeDocument.title == title, EmployeeDocument.employee_id == target_emp_id)
        .count()
    )
    key, size, ctype = await storage_service.save_upload(ctx.tenant_id, "documents", file)
    doc = EmployeeDocument(
        tenant_id=ctx.tenant_id,
        employee_id=target_emp_id,
        category=category,
        title=title,
        file_name=file.filename or "document",
        file_key=key,
        content_type=ctype,
        file_size_bytes=size,
        version=existing_v + 1,
        expiry_date=expiry_date,
        is_company_policy=is_company_policy,
        uploaded_by=ctx.user.id,
    )
    db.add(doc)
    log_audit(db, ctx.tenant_id, "DOCUMENT_UPLOADED", "document", doc.id, ctx.user.id, ctx.user.email)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/documents/{doc_id}/download")
def download_document(doc_id: str, ctx: CurrentContext = Depends(require_permissions("documents:read")), db: Session = Depends(get_db)):
    doc = db.query(EmployeeDocument).filter(EmployeeDocument.id == doc_id, EmployeeDocument.tenant_id == ctx.tenant_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if ctx.data_scope == "SELF" and not doc.is_company_policy and (not ctx.employee or doc.employee_id != ctx.employee.id):
        raise HTTPException(status_code=403, detail="Unauthorized document access")
    data = storage_service.read_bytes(ctx.tenant_id, doc.file_key)
    return Response(content=data, media_type=doc.content_type, headers={"Content-Disposition": f"attachment; filename={doc.file_name}"})


# --- Training & Development ---
class TrainingProgramCreate(BaseModel):
    title: str
    category: str = "TECHNICAL"
    trainer_name: Optional[str] = None
    start_date: date
    end_date: date
    duration_hours: int = 4
    max_seats: int = 30
    resource_url: Optional[str] = None
    description: Optional[str] = None


class EnrollmentProgress(BaseModel):
    completion_percent: int
    assessment_score: Optional[int] = None
    feedback: Optional[str] = None


@router.get("/training/programs")
def list_training_programs(ctx: CurrentContext = Depends(require_permissions("training:read")), db: Session = Depends(get_db)):
    progs = db.query(TrainingProgram).filter(TrainingProgram.tenant_id == ctx.tenant_id).all()
    enrollments = db.query(TrainingEnrollment).filter(TrainingEnrollment.tenant_id == ctx.tenant_id).all()
    out = []
    for p in progs:
        p_enr = [e for e in enrollments if e.program_id == p.id]
        my_enr = next((e for e in p_enr if ctx.employee and e.employee_id == ctx.employee.id), None)
        out.append(
            {
                "id": p.id,
                "title": p.title,
                "category": p.category,
                "trainer_name": p.trainer_name,
                "start_date": p.start_date,
                "end_date": p.end_date,
                "duration_hours": p.duration_hours,
                "max_seats": p.max_seats,
                "enrolled_count": len(p_enr),
                "status": p.status,
                "description": p.description,
                "my_enrollment": {
                    "id": my_enr.id,
                    "status": my_enr.status,
                    "completion_percent": my_enr.completion_percent,
                    "certificate_code": my_enr.certificate_code,
                }
                if my_enr
                else None,
            }
        )
    return out


@router.post("/training/programs", status_code=status.HTTP_201_CREATED)
def create_training_program(payload: TrainingProgramCreate, ctx: CurrentContext = Depends(require_permissions("training:write")), db: Session = Depends(get_db)):
    tp = TrainingProgram(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(tp)
    db.commit()
    db.refresh(tp)
    return tp


@router.post("/training/programs/{program_id}/enroll")
def enroll_training(program_id: str, employee_id: Optional[str] = None, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    emp_id = employee_id or (ctx.employee.id if ctx.employee else None)
    if not emp_id:
        raise HTTPException(status_code=400, detail="Employee ID required")
    existing = (
        db.query(TrainingEnrollment)
        .filter(TrainingEnrollment.tenant_id == ctx.tenant_id, TrainingEnrollment.program_id == program_id, TrainingEnrollment.employee_id == emp_id)
        .first()
    )
    if existing:
        return existing
    enr = TrainingEnrollment(tenant_id=ctx.tenant_id, program_id=program_id, employee_id=emp_id)
    db.add(enr)
    db.commit()
    db.refresh(enr)
    return enr


@router.patch("/training/enrollments/{enrollment_id}")
def update_training_progress(enrollment_id: str, payload: EnrollmentProgress, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    enr = db.query(TrainingEnrollment).filter(TrainingEnrollment.id == enrollment_id, TrainingEnrollment.tenant_id == ctx.tenant_id).first()
    if not enr:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    enr.completion_percent = max(0, min(100, payload.completion_percent))
    enr.assessment_score = payload.assessment_score
    enr.feedback = payload.feedback
    if enr.completion_percent >= 100:
        enr.status = "COMPLETED"
        if not enr.certificate_code:
            enr.certificate_code = f"CERT-{enr.id[:8].upper()}"
    elif enr.completion_percent > 0:
        enr.status = "IN_PROGRESS"
    db.commit()
    return enr
