from fastapi import APIRouter

from app.api.v1.endpoints import (
    attendance,
    auth,
    employees,
    engagement,
    leave,
    organization,
    payroll,
    recruitment,
    talent,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organization.router)
api_router.include_router(employees.router)
api_router.include_router(attendance.router)
api_router.include_router(leave.router)
api_router.include_router(payroll.router)
api_router.include_router(recruitment.router)
api_router.include_router(talent.router)
api_router.include_router(engagement.router)
