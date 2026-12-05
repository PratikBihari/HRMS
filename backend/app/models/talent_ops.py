from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, SoftDeleteMixin, TenantMixin, TimestampMixin, new_uuid


class RecruitmentJob(Base, TenantMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "recruitment_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    job_code: Mapped[str] = mapped_column(String(40), nullable=False)
    department_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    branch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("branches.id", ondelete="SET NULL"), nullable=True
    )
    employment_type: Mapped[str] = mapped_column(String(40), default="FULL_TIME", nullable=False)
    experience_range: Mapped[str] = mapped_column(String(60), default="2-5 Years", nullable=False)
    salary_min_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    salary_max_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    openings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)  # DRAFT, OPEN, PAUSED, CLOSED
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    requirements: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hiring_manager_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class Candidate(Base, TenantMixin, TimestampMixin):
    __tablename__ = "candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    current_company: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    total_experience_years: Mapped[float] = mapped_column(Numeric(4, 1), default=0.0, nullable=False)
    expected_ctc_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    notice_period_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    resume_file_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="CAREER_PAGE", nullable=False)
    stage: Mapped[str] = mapped_column(
        String(32), default="APPLIED", nullable=False, index=True
    )  # APPLIED, SCREENING, SHORTLISTED, INTERVIEW, SELECTED, OFFER_RELEASED, HIRED, REJECTED
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    offer_ctc_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    offer_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)  # RELEASED, ACCEPTED, DECLINED
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Interview(Base, TenantMixin, TimestampMixin):
    __tablename__ = "interviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    candidate_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    round_name: Mapped[str] = mapped_column(String(100), nullable=False)
    interviewer_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    meeting_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="SCHEDULED", nullable=False)
    score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendation: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # STRONG_HIRE, HIRE, HOLD, NO_HIRE


class PerformanceCycle(Base, TenantMixin, TimestampMixin):
    __tablename__ = "performance_cycles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    cycle_type: Mapped[str] = mapped_column(String(32), default="ANNUAL", nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class Goal(Base, TenantMixin, TimestampMixin):
    __tablename__ = "goals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("performance_cycles.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    goal_type: Mapped[str] = mapped_column(String(24), default="OKR", nullable=False)  # OKR, KPI
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weightage: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_value: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    current_value: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS", nullable=False)


class PerformanceReview(Base, TenantMixin, TimestampMixin):
    __tablename__ = "performance_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cycle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("performance_cycles.id", ondelete="CASCADE"), nullable=False
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    self_rating: Mapped[Optional[float]] = mapped_column(Numeric(3, 2), nullable=True)
    self_assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    manager_rating: Mapped[Optional[float]] = mapped_column(Numeric(3, 2), nullable=True)
    manager_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    peer_feedback_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    final_rating: Mapped[Optional[float]] = mapped_column(Numeric(3, 2), nullable=True)
    pip_recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    promotion_recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    appraisal_percent: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING_SELF", nullable=False)


class Reimbursement(Base, TenantMixin, TimestampMixin):
    __tablename__ = "reimbursements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # TRAVEL, FOOD, ACCOMMODATION, TRANSPORT, OTHER
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    receipt_file_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)  # PENDING, APPROVED, REJECTED, PAID
    approved_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    payment_reference: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)


class Asset(Base, TenantMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    asset_tag: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # LAPTOP, DESKTOP, MOBILE, LICENSE, ACCESSORY
    brand_model: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    purchase_cost_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    condition: Mapped[str] = mapped_column(String(32), default="GOOD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", nullable=False)  # AVAILABLE, ASSIGNED, MAINTENANCE, RETIRED
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AssetAssignment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "asset_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False)
    returned_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    condition_on_issue: Mapped[str] = mapped_column(String(32), default="GOOD", nullable=False)
    condition_on_return: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class TrainingProgram(Base, TenantMixin, TimestampMixin):
    __tablename__ = "training_programs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(60), default="TECHNICAL", nullable=False)
    trainer_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_hours: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    max_seats: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    resource_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="UPCOMING", nullable=False)


class TrainingEnrollment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "training_enrollments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    program_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("training_programs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="ENROLLED", nullable=False)  # ENROLLED, IN_PROGRESS, COMPLETED
    completion_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assessment_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    certificate_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class HelpdeskTicket(Base, TenantMixin, TimestampMixin):
    __tablename__ = "helpdesk_tickets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    ticket_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # PAYROLL, LEAVE, IT_ASSET, POLICY, ONBOARDING
    priority: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)  # LOW, MEDIUM, HIGH, URGENT
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)  # OPEN, IN_PROGRESS, RESOLVED, CLOSED
    assigned_to_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TicketComment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "ticket_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    ticket_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("helpdesk_tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)


class Announcement(Base, TenantMixin, TimestampMixin):
    __tablename__ = "announcements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="COMPANY", nullable=False)  # COMPANY, DEPARTMENT, POLICY, EVENT
    department_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    published_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    expires_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class AnnouncementRead(Base, TenantMixin, TimestampMixin):
    __tablename__ = "announcement_reads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)


class Notification(Base, TenantMixin, TimestampMixin):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(24), default="IN_APP", nullable=False)  # IN_APP, EMAIL, SMS, WHATSAPP
    category: Mapped[str] = mapped_column(String(40), default="SYSTEM", nullable=False)
    link: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(24), default="DELIVERED", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class NotificationPreference(Base, TenantMixin, TimestampMixin):
    __tablename__ = "notification_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    whatsapp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class WorkflowRule(Base, TenantMixin, TimestampMixin):
    __tablename__ = "workflow_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(60), nullable=False)  # NEW_JOINEE, PROBATION_DUE, LEAVE_ACCRUAL, PAYROLL_REMINDER, BIRTHDAY, DOC_EXPIRY
    cron_schedule: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkflowLog(Base, TenantMixin, TimestampMixin):
    __tablename__ = "workflow_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workflow_rule_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    trigger_event: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="SUCCESS", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)


class AuditLog(Base, TenantMixin, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    actor_email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
