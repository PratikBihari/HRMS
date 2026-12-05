# YDM HRMS — User & Administrator Manual

## Demo Accounts (Seed Data — Tenant: `ydm-tech`)
Password for all demo accounts: `YdmHrms@2026!`

| Role | Email | Capabilities |
|---|---|---|
| Organization Admin | `admin@ydm.in` | Full organization control, RBAC, branches, departments, settings |
| HR Admin | `hr@ydm.in` | Employee lifecycle, Excel import/export, attendance/leave approvals |
| Payroll Admin | `payroll@ydm.in` | Salary structures, statutory rules, payroll runs, PDF payslips, bank CSV, F&F |
| Manager | `manager@ydm.in` | Team attendance, leave approvals, team performance reviews |
| Employee | `employee@ydm.in` | ESS profile, check-in/out, leave apply, payslip PDFs, expenses, helpdesk |
| Recruiter | `recruiter@ydm.in` | Job postings, public career page, ATS candidate pipeline, interviews |
| Auditor | `auditor@ydm.in` | Read-only access across reports, payroll, and security audit logs |

## Key Workflows
1. **Onboarding & Employee Lifecycle:** Navigate to **Employee Management** → **Add Employee** (or **Import Excel**). Click **Profile** to view masked statutory PII or trigger **Lifecycle Action** (Confirm, Promote, Transfer, Resign, Exit Clearance).
2. **Attendance & Shifts:** Use **Quick Check-In** on the Dashboard or visit **Attendance** for Web/Mobile/GPS clock-in, break toggle, check-out, and regularization requests.
3. **Leave Management:** Visit **Leave Management** to view holiday-adjusted balances, apply for CL/SL/EL/PL/ML/PAT/COMP/LWP, or approve pending team requests.
4. **Indian Payroll Processing:** Visit **Payroll** → select Month/Year → **Preview / Recompute Payroll** → optionally hold/release individual salaries → **Approve & Finalize** to generate PDF payslips and download the NEFT/RTGS **Bank CSV**.
5. **Public Careers Portal:** Open `/careers/ydm-tech` to view published roles and submit candidate applications with resume upload.
