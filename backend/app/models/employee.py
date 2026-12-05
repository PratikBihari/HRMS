from datetime import date
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, SoftDeleteMixin, TenantMixin, TimestampMixin, new_uuid


class Employee(Base, TenantMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "employees"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    employee_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    work_email: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    personal_email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    marital_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    blood_group: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    current_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    permanent_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    profile_picture_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    branch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("branches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    department_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    designation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("designations.id", ondelete="SET NULL"), nullable=True
    )
    reporting_manager_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)

    employment_type: Mapped[str] = mapped_column(String(40), default="FULL_TIME", nullable=False)
    lifecycle_stage: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False, index=True)
    date_of_joining: Mapped[date] = mapped_column(Date, nullable=False)
    probation_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    confirmation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    resignation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    exit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    work_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    work_state: Mapped[str] = mapped_column(String(60), default="Maharashtra", nullable=False)

    # Encrypted sensitive statutory identifiers (AES-256 Fernet)
    pan_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aadhaar_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uan_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    pf_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    esi_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    tax_regime: Mapped[str] = mapped_column(String(16), default="NEW", nullable=False)

    # Structured nested records
    emergency_contacts: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    education_records: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    experience_records: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    exit_clearance: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "employee_code", name="uq_emp_tenant_code"),
        UniqueConstraint("tenant_id", "work_email", name="uq_emp_tenant_email"),
    )


class EmployeeBankDetail(Base, TenantMixin, TimestampMixin):
    __tablename__ = "employee_bank_details"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    account_holder_name: Mapped[str] = mapped_column(String(160), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    branch_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    account_number_enc: Mapped[str] = mapped_column(Text, nullable=False)
    ifsc_code_enc: Mapped[str] = mapped_column(Text, nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(30), default="NEFT", nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class EmployeeDocument(Base, TenantMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "employee_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # OFFER_LETTER, POLICY, ID_PROOF, etc.
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_key: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/pdf", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    is_company_policy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_confidential: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class EmployeeEmploymentHistory(Base, TenantMixin, TimestampMixin):
    __tablename__ = "employee_employment_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # JOINED, CONFIRMED, PROMOTION, TRANSFER, EXIT
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    from_state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    to_state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
