# YDM HRMS — System Architecture & Implementation Plan

**Product:** YDM HRMS (Your Digital Manager)  
**Application Type:** Multi-Tenant Enterprise SaaS Web Application  
**Primary Market:** India (INR ₹, `Asia/Kolkata`, PF/ESI/PT/TDS/Gratuity, DPDP Act 2023)

---

## 1. High-Level System Architecture

```
                        ┌──────────────────────────────┐
                        │        Clients / Browsers     │
                        │  Desktop / Tablet / Mobile    │
                        └──────────────┬───────────────┘
                                       │ HTTPS (TLS 1.3)
                        ┌──────────────▼───────────────┐
                        │      Nginx Reverse Proxy      │
                        │  Rate Limit / Security Headers│
                        └──────┬───────────────┬───────┘
                               │               │
              ┌────────────────▼──┐         ┌──▼────────────────────┐
              │   Next.js 15 App  │         │  FastAPI Backend API  │
              │  TypeScript + UI  │         │  REST + SSE + OpenAPI │
              │  Tailwind + Motion│         │  Argon2id + JWT + RBAC│
              └───────────────────┘         └──┬─────────┬──────────┘
                                               │         │
                     ┌─────────────────────────┘         └──────────────────────┐
                     ▼                                                          ▼
      ┌──────────────────────────────┐                           ┌──────────────────────────────┐
      │       PostgreSQL 16          │                           │          Redis 7             │
      │  Normalized Multi-Tenant DB  │                           │  Sessions / Cache / RateLimit│
      │  SQLAlchemy 2.0 + Alembic    │                           │  Background Task Queue       │
      └──────────────────────────────┘                           └──────────────┬───────────────┘
                                                                                │
                                                                 ┌──────────────▼───────────────┐
                                                                 │   Background Worker / Cron   │
                                                                 │  Accruals, Reminders, Payroll│
                                                                 └──────────────┬───────────────┘
                                                                                │
                                                                 ┌──────────────▼───────────────┐
                                                                 │   S3 / MinIO Object Storage  │
                                                                 │  Resumes, Docs, Payslips, Bkp│
                                                                 └──────────────────────────────┘
```

---

## 2. Folder Structure

```
HRMS/
├── backend/
│   ├── alembic/                     # Database migrations
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── deps.py          # Auth, Tenant & RBAC dependencies
│   │   │       ├── router.py        # Central v1 API router
│   │   │       └── endpoints/       # Modular domain routers (20 modules)
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic settings
│   │   │   ├── security.py          # Argon2id, JWT, MFA TOTP, AES-256-GCM PII encryption
│   │   │   ├── rbac.py              # Permission matrix & enforcement
│   │   │   ├── database.py          # SQLAlchemy session, tenant context, pooling
│   │   │   ├── cache.py             # Redis + local fallback cache & rate limiter
│   │   │   ├── storage.py           # S3/MinIO + local scoped secure storage
│   │   │   └── events.py            # SSE notification bus & audit hooks
│   │   ├── models/                  # Normalized SQLAlchemy 2.0 ORM models
│   │   ├── schemas/                 # Pydantic v2 request/response schemas
│   │   ├── services/                # Business logic (Payroll engine, Attendance, Leave, PDF/Excel)
│   │   ├── workers/                 # Scheduled & async automation workflows
│   │   ├── seed.py                  # Realistic Indian enterprise seed data
│   │   └── main.py                  # FastAPI entrypoint, CORS, CSRF/XSS/headers, OpenAPI
│   ├── tests/                       # Pytest unit, integration, payroll & security tests
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                     # Next.js App Router pages (auth, dashboard, 20 modules, careers)
│   │   ├── components/
│   │   │   ├── ui/                  # Accessible design-system primitives (Dialog, Table, Button, etc.)
│   │   │   ├── layout/              # Sidebar, TopNav, OrgSwitcher, MobileDrawer, ThemeToggle
│   │   │   ├── charts/              # Recharts interactive visualizations
│   │   │   └── modules/             # Module-specific interactive views & forms
│   │   ├── lib/
│   │   │   ├── api-client.ts        # Typed REST client with auto refresh-token rotation
│   │   │   ├── auth-context.tsx     # Session, RBAC hooks, SSE notifications
│   │   │   ├── formatters.ts        # INR (₹), IST (Asia/Kolkata), Indian numbers
│   │   │   └── validators/          # Zod schemas matching backend contracts
│   │   └── types/                   # TypeScript domain interfaces
│   ├── tests/                       # Vitest & Playwright E2E specs
│   ├── Dockerfile
│   └── package.json
├── infra/
│   ├── nginx/                       # Reverse proxy & TLS config
│   ├── scripts/                     # Encrypted PostgreSQL backup & restore scripts
│   └── monitoring/                  # Healthcheck & Prometheus/logging config
├── docs/                            # Architecture, ER Diagram, Design System, API, User Manual, Security
├── docker-compose.yml               # Production-ready multi-service stack
└── .env.example                     # Environment configuration template
```

---

## 3. Multi-Tenancy & Security Model

1. **Tenant Isolation:** Every business table carries `tenant_id` (UUID, indexed). Every database query in the service/dependency layer scopes strictly by `current_user.tenant_id` (with `Super Admin` explicitly able to inspect/manage platform tenants via dedicated endpoints). Cross-tenant ID access returns `404`/`403` and is logged in `audit_logs`.
2. **Authentication & Sessions:**
   - Passwords hashed with **Argon2id**.
   - Short-lived **JWT Access Token** + **Refresh Token Rotation** stored hashed in `user_sessions` (supporting device listing, revocation, and logout-all-devices).
   - **Account Lockout:** 5 failed attempts lock account for 15 minutes with audit entry.
   - **MFA (TOTP):** QR/secret enrollment + 6-digit verification.
   - **Email Verification & Password Reset:** Signed single-use expiring tokens.
   - **Google OAuth:** Configurable client ID/flow endpoint with verified identity linking.
3. **PII Encryption & DPDP Act 2023 Compliance:**
   - Sensitive fields (PAN, Aadhaar, Bank Account Number, IFSC) are encrypted at rest via AES-256-GCM (Fernet/AESGCM derived from `ENCRYPTION_KEY`) and masked in API responses (`XXXX-XXXX-1234`) unless authorized with `employees:view_sensitive`.
   - Consent & data-retention controls plus audit trail on all sensitive reads/writes.
4. **Granular RBAC:**
   - 10 Default Roles: `Super Admin`, `Organization Admin`, `HR Admin`, `HR Executive`, `Payroll Admin`, `Department Head`, `Manager`, `Employee`, `Recruiter`, `Auditor`.
   - Custom role creation, module+action permission matrix (`module:action`), plus data scopes (`ALL`, `DEPARTMENT`, `BRANCH`, `TEAM`, `SELF`).

---

## 4. Indian Payroll Engine Architecture

- **Configurable Statutory Rules (`payroll_statutory_rules` & `system_settings`):** Effective-dated rules per tenant (never hardcoded):
  - **EPF:** Configurable employee/employer rates, wage ceiling (e.g., ₹15,000 cap toggle or actual basic).
  - **ESI:** Configurable gross wage threshold (e.g., ₹21,000), employee/employer percentages.
  - **Professional Tax (PT):** Configurable state/month slab tables (e.g., Maharashtra, Karnataka, Telangana, Gujarat).
  - **TDS (Income Tax):** Configurable New/Old regime slab tables, standard deduction, surcharge/cess (4% Health & Education Cess).
  - **Gratuity:** Configurable eligibility years & formula `(Basic + DA) * 15 / 26 * years`.
- **Execution Pipeline:**
  1. **Preview Run (`DRAFT`)**: Pulls active employees, attendance LOP days, overtime hours, approved arrears/bonuses, active loans/advances, and salary structures. Computes earnings, deductions, net pay, and employer contributions.
  2. **Review & Hold**: HR/Payroll Admin can inspect line items, place individual employees on salary hold, or override one-off adjustments with audit reason.
  3. **Approve & Lock (`APPROVED` -> `PAID`)**: Generates immutable payslip snapshots, PDFs, NEFT/RTGS bank transfer statement (CSV/Excel), loan installment deductions, and triggers SSE + in-app notifications.

---

## 5. Module Dependency & Phased Roadmap

- **Phase 1:** Architecture, ER Diagram, UI Design System, API Specification, Implementation Plan.
- **Phase 2:** Backend Core + PostgreSQL/SQLAlchemy Models + Alembic + Auth/MFA/Sessions + Multi-Tenant RBAC + Next.js App Shell + Theme + Navigation + Live Dashboard.
- **Phase 3:** Organization/Branches/Depts/Designations, Employee Lifecycle & Directory (Excel Import/Export, Bank/PAN/Aadhaar encryption), Attendance (Check-in/out, GPS, Breaks, Corrections, Holidays), Leave (Policies, Balances, Accrual, Multi-level Approval), Shift & Roster, ESS & MSS Portals.
- **Phase 4:** Indian Payroll Engine + PDF Payslips + Bank Transfer + F&F Settlement, Recruitment ATS + Public Careers Page + Offer Letters, Performance (Cycles, OKRs/Goals, Self/Manager/360 Reviews, PIP), Expenses, Assets, Documents (Expiry & Versioning), Training, Helpdesk (SLA).
- **Phase 5:** Reports & Analytics (CSV/Excel/PDF/Print), Automation Workflows & Background Scheduler, Centralized Notifications (SSE + Email/SMS/WhatsApp adapters), Announcements, HR Calendar, System Admin & Audit Logs.
- **Phase 6:** Comprehensive Pytest Suite (Unit, Integration, Payroll, Tenant Isolation, Security), Frontend Typecheck/Build/Tests, Docker/Compose/Nginx, Backup/Restore Scripts, Deployment & User Documentation.
