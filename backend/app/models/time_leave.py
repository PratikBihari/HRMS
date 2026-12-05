from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, TenantMixin, TimestampMixin, new_uuid


class Holiday(Base, TenantMixin, TimestampMixin):
    __tablename__ = "holidays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    holiday_type: Mapped[str] = mapped_column(String(32), default="PUBLIC", nullable=False)  # PUBLIC, COMPANY, OPTIONAL
    branch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("branches.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("tenant_id", "date", "name", name="uq_holiday_tenant_date_name"),)


class Shift(Base, TenantMixin, TimestampMixin):
    __tablename__ = "shifts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    break_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    min_half_day_minutes: Mapped[int] = mapped_column(Integer, default=240, nullable=False)
    min_full_day_minutes: Mapped[int] = mapped_column(Integer, default=480, nullable=False)
    is_night_shift: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_rotational: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weekly_offs: Mapped[list] = mapped_column(JSONType, default=lambda: [5, 6], nullable=False)  # 0=Mon..6=Sun

    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_shift_tenant_code"),)


class ShiftAssignment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "shift_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ShiftSwapRequest(Base, TenantMixin, TimestampMixin):
    __tablename__ = "shift_swap_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    requester_employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    target_employee_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    requested_shift_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False
    )
    swap_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class Attendance(Base, TenantMixin, TimestampMixin):
    __tablename__ = "attendance"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("shifts.id", ondelete="SET NULL"), nullable=True
    )
    check_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    break_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    work_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overtime_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PRESENT", nullable=False)  # PRESENT, HALF_DAY, ABSENT, LOP
    source: Mapped[str] = mapped_column(String(24), default="WEB", nullable=False)  # WEB, MOBILE, GPS, BIOMETRIC
    gps_lat: Mapped[Optional[float]] = mapped_column(Numeric(10, 6), nullable=True)
    gps_lng: Mapped[Optional[float]] = mapped_column(Numeric(10, 6), nullable=True)
    is_late: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_early_departure: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("tenant_id", "employee_id", "date", name="uq_att_emp_date"),)


class AttendanceCorrection(Base, TenantMixin, TimestampMixin):
    __tablename__ = "attendance_corrections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attendance_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("attendance.id", ondelete="SET NULL"), nullable=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    requested_check_in: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    requested_check_out: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    review_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class LeaveType(Base, TenantMixin, TimestampMixin):
    __tablename__ = "leave_types"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(24), nullable=False)  # CL, SL, EL, PL, ML, PAT, COMP, LWP
    is_paid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    annual_quota: Mapped[float] = mapped_column(Numeric(6, 2), default=12.0, nullable=False)
    accrual_frequency: Mapped[str] = mapped_column(String(24), default="MONTHLY", nullable=False)
    max_carry_forward: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    encashable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_document: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_half_day: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_leave_type_code"),)


class LeavePolicy(Base, TenantMixin, TimestampMixin):
    __tablename__ = "leave_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    leave_type_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False
    )
    applicable_employment_type: Mapped[str] = mapped_column(String(40), default="ALL", nullable=False)
    min_tenure_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sandwich_rule_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    multi_level_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    encashment_max_days: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    rules_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class LeaveBalance(Base, TenantMixin, TimestampMixin):
    __tablename__ = "leave_balances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    accrued: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    carried_forward: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    used: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    pending: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)
    encashed: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0, nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "employee_id", "leave_type_id", "year", name="uq_leave_bal"),)


class LeaveApplication(Base, TenantMixin, TimestampMixin):
    __tablename__ = "leave_applications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_count: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    is_half_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)  # PENDING, LEVEL1_APPROVED, APPROVED, REJECTED, CANCELLED
    current_approval_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    required_approval_levels: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approver_l1_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    approver_l2_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
