from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentContext, log_audit, require_permissions
from app.core.database import get_db
from app.core.storage import storage_service
from app.models import Candidate, Department, Interview, RecruitmentJob, Tenant

router = APIRouter(prefix="/recruitment", tags=["Recruitment & ATS"])

STAGES = ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "SELECTED", "OFFER_RELEASED", "HIRED", "REJECTED"]


class JobCreate(BaseModel):
    title: str
    job_code: str
    department_id: Optional[str] = None
    branch_id: Optional[str] = None
    employment_type: str = "FULL_TIME"
    experience_range: str = "2-5 Years"
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    openings: int = 1
    is_published: bool = True
    description: str
    requirements: str = ""


class CandidateCreate(BaseModel):
    job_id: str
    full_name: str
    email: EmailStr
    phone: Optional[str] = None
    current_company: Optional[str] = None
    total_experience_years: float = 0.0
    expected_ctc_inr: Optional[float] = None
    notice_period_days: int = 30
    source: str = "DIRECT"
    notes: Optional[str] = None


class StageUpdate(BaseModel):
    stage: str
    rating: Optional[int] = None
    offer_ctc_inr: Optional[float] = None
    offer_status: Optional[str] = None
    notes: Optional[str] = None


class InterviewSchedule(BaseModel):
    candidate_id: str
    round_name: str
    interviewer_id: Optional[str] = None
    scheduled_at: datetime
    duration_minutes: int = 45
    meeting_link: Optional[str] = None


class InterviewFeedback(BaseModel):
    score: int
    feedback: str
    recommendation: str  # STRONG_HIRE, HIRE, HOLD, NO_HIRE


@router.get("/jobs")
def list_jobs(ctx: CurrentContext = Depends(require_permissions("recruitment:read")), db: Session = Depends(get_db)):
    jobs = db.query(RecruitmentJob).filter(RecruitmentJob.tenant_id == ctx.tenant_id, RecruitmentJob.deleted_at.is_(None)).all()
    dept_map = {d.id: d.name for d in db.query(Department).filter(Department.tenant_id == ctx.tenant_id).all()}
    out = []
    for j in jobs:
        c_count = db.query(Candidate).filter(Candidate.job_id == j.id, Candidate.tenant_id == ctx.tenant_id).count()
        out.append(
            {
                "id": j.id,
                "title": j.title,
                "job_code": j.job_code,
                "department_id": j.department_id,
                "department_name": dept_map.get(j.department_id, "General"),
                "employment_type": j.employment_type,
                "experience_range": j.experience_range,
                "salary_min_inr": float(j.salary_min_inr) if j.salary_min_inr else None,
                "salary_max_inr": float(j.salary_max_inr) if j.salary_max_inr else None,
                "openings": j.openings,
                "status": j.status,
                "is_published": j.is_published,
                "description": j.description,
                "requirements": j.requirements,
                "applicant_count": c_count,
            }
        )
    return out


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, ctx: CurrentContext = Depends(require_permissions("recruitment:write")), db: Session = Depends(get_db)):
    job = RecruitmentJob(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/careers/{tenant_slug}")
def public_career_page(tenant_slug: str, db: Session = Depends(get_db)):
    tenant = db.query(Tenant).filter(Tenant.slug == tenant_slug, Tenant.deleted_at.is_(None)).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Career portal not found")
    jobs = (
        db.query(RecruitmentJob)
        .filter(
            RecruitmentJob.tenant_id == tenant.id,
            RecruitmentJob.status == "OPEN",
            RecruitmentJob.is_published.is_(True),
            RecruitmentJob.deleted_at.is_(None),
        )
        .all()
    )
    return {"company_name": tenant.name, "tenant_slug": tenant.slug, "jobs": jobs}


@router.post("/careers/{tenant_slug}/apply", status_code=status.HTTP_201_CREATED)
async def public_apply(
    tenant_slug: str,
    job_id: str = Form(...),
    full_name: str = Form(...),
    email: EmailStr = Form(...),
    phone: Optional[str] = Form(None),
    total_experience_years: float = Form(0.0),
    resume: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    tenant = db.query(Tenant).filter(Tenant.slug == tenant_slug).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Company not found")
    job = db.query(RecruitmentJob).filter(RecruitmentJob.id == job_id, RecruitmentJob.tenant_id == tenant.id, RecruitmentJob.status == "OPEN").first()
    if not job:
        raise HTTPException(status_code=404, detail="Job opening closed or not found")

    resume_key = None
    if resume:
        resume_key, _, _ = await storage_service.save_upload(tenant.id, "resumes", resume)

    cand = Candidate(
        tenant_id=tenant.id,
        job_id=job.id,
        full_name=full_name,
        email=email,
        phone=phone,
        total_experience_years=total_experience_years,
        resume_file_key=resume_key,
        source="CAREER_PAGE",
        stage="APPLIED",
    )
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return {"id": cand.id, "message": "Application submitted successfully", "stage": cand.stage}


@router.get("/candidates")
def list_candidates(
    job_id: Optional[str] = None,
    stage: Optional[str] = None,
    ctx: CurrentContext = Depends(require_permissions("recruitment:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Candidate).filter(Candidate.tenant_id == ctx.tenant_id)
    if job_id:
        q = q.filter(Candidate.job_id == job_id)
    if stage:
        q = q.filter(Candidate.stage == stage)
    rows = q.order_by(Candidate.created_at.desc()).all()
    job_map = {j.id: j.title for j in db.query(RecruitmentJob).filter(RecruitmentJob.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": c.id,
            "job_id": c.job_id,
            "job_title": job_map.get(c.job_id, ""),
            "full_name": c.full_name,
            "email": c.email,
            "phone": c.phone,
            "current_company": c.current_company,
            "total_experience_years": float(c.total_experience_years),
            "expected_ctc_inr": float(c.expected_ctc_inr) if c.expected_ctc_inr else None,
            "notice_period_days": c.notice_period_days,
            "stage": c.stage,
            "rating": c.rating,
            "offer_ctc_inr": float(c.offer_ctc_inr) if c.offer_ctc_inr else None,
            "offer_status": c.offer_status,
            "source": c.source,
            "notes": c.notes,
        }
        for c in rows
    ]


@router.post("/candidates", status_code=status.HTTP_201_CREATED)
def create_candidate(payload: CandidateCreate, ctx: CurrentContext = Depends(require_permissions("recruitment:write")), db: Session = Depends(get_db)):
    job = db.query(RecruitmentJob).filter(RecruitmentJob.id == payload.job_id, RecruitmentJob.tenant_id == ctx.tenant_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    cand = Candidate(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return cand


@router.patch("/candidates/{candidate_id}/stage")
def update_candidate_stage(
    candidate_id: str,
    payload: StageUpdate,
    ctx: CurrentContext = Depends(require_permissions("recruitment:write")),
    db: Session = Depends(get_db),
):
    if payload.stage not in STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage. Must be one of {STAGES}")
    cand = db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.tenant_id == ctx.tenant_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    cand.stage = payload.stage
    if payload.rating is not None:
        cand.rating = payload.rating
    if payload.offer_ctc_inr is not None:
        cand.offer_ctc_inr = payload.offer_ctc_inr
    if payload.offer_status is not None:
        cand.offer_status = payload.offer_status
    if payload.notes is not None:
        cand.notes = payload.notes
    log_audit(db, ctx.tenant_id, "CANDIDATE_STAGE_UPDATED", "candidate", cand.id, ctx.user.id, ctx.user.email, metadata={"stage": payload.stage})
    db.commit()
    return cand


@router.get("/interviews")
def list_interviews(ctx: CurrentContext = Depends(require_permissions("recruitment:read")), db: Session = Depends(get_db)):
    rows = db.query(Interview).filter(Interview.tenant_id == ctx.tenant_id).order_by(Interview.scheduled_at.asc()).all()
    cand_map = {c.id: c.full_name for c in db.query(Candidate).filter(Candidate.tenant_id == ctx.tenant_id).all()}
    return [
        {
            "id": i.id,
            "candidate_id": i.candidate_id,
            "candidate_name": cand_map.get(i.candidate_id, ""),
            "round_name": i.round_name,
            "scheduled_at": i.scheduled_at,
            "duration_minutes": i.duration_minutes,
            "meeting_link": i.meeting_link,
            "status": i.status,
            "score": i.score,
            "feedback": i.feedback,
            "recommendation": i.recommendation,
        }
        for i in rows
    ]


@router.post("/interviews", status_code=status.HTTP_201_CREATED)
def schedule_interview(payload: InterviewSchedule, ctx: CurrentContext = Depends(require_permissions("recruitment:write")), db: Session = Depends(get_db)):
    iv = Interview(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(iv)
    db.commit()
    db.refresh(iv)
    return iv


@router.post("/interviews/{interview_id}/feedback")
def submit_interview_feedback(
    interview_id: str,
    payload: InterviewFeedback,
    ctx: CurrentContext = Depends(require_permissions("recruitment:write")),
    db: Session = Depends(get_db),
):
    iv = db.query(Interview).filter(Interview.id == interview_id, Interview.tenant_id == ctx.tenant_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interview not found")
    iv.score = payload.score
    iv.feedback = payload.feedback
    iv.recommendation = payload.recommendation
    iv.status = "COMPLETED"
    db.commit()
    return iv
