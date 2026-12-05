# YDM HRMS — Enterprise Human Resource Management System

**Product Owner:** YDM – Your Digital Manager  
**Market:** India (`INR ₹`, `Asia/Kolkata`, EPF/ESI/PT/TDS/Gratuity, DPDP Act 2023)

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLAlchemy + Alembic)
```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --reload --port 8000
```
API Swagger docs: `http://localhost:8000/docs`

### 2. Frontend (Next.js 15 + TypeScript + Tailwind + Framer Motion)
```bash
cd frontend
npm run dev
```
Open `http://localhost:3000` (sign in with `admin@ydm.in` / `YdmHrms@2026!`).

### 3. Production Stack (Docker Compose)
```bash
cp .env.example .env
docker compose up -d --build
```

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Database ER Diagram](docs/ER_DIAGRAM.md)
- [UI Design System](docs/DESIGN_SYSTEM.md)
- [Deployment & DR Plan](docs/DEPLOYMENT_AND_DR.md)
- [Security & DPDP Checklist](docs/SECURITY_CHECKLIST.md)
- [User Manual](docs/USER_MANUAL.md)
