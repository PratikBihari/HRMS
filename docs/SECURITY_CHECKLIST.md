# YDM HRMS — Security & DPDP Act 2023 Compliance Checklist

| Control | Implementation | Status |
|---|---|---|
| Password Hashing | Argon2id (`time_cost=3, memory=64MB`) | Verified |
| JWT & Refresh Rotation | HS256 short-lived JWT + SHA-256 hashed rotating refresh sessions | Verified |
| Account Lockout | 5 failed attempts lock account for 15 minutes + login history | Verified |
| Multi-Factor Auth | TOTP (`pyotp`) setup, enable, login challenge, disable | Verified |
| Multi-Tenant Isolation | Strict `tenant_id` scoping on all queries + cross-tenant tests | Verified |
| RBAC Enforcement | Backend `require_permissions` + `data_scope` (`ALL`/`DEPT`/`BRANCH`/`TEAM`/`SELF`) | Verified |
| PII Encryption at Rest | AES-256 Fernet encryption for PAN, Aadhaar, Bank Account, IFSC, MFA secrets | Verified |
| PII Masking | Masked by default; unmasked only with `employees:view_sensitive` + audit log | Verified |
| File Upload Security | Extension allowlist, 10 MB limit, filename sanitization, tenant-scoped keys | Verified |
| HTTP Security Headers | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` | Verified |
| Rate Limiting | Sliding-window per-IP/path limiter via Redis (with memory fallback) | Verified |
| DPDP Act 2023 | Explicit consent timestamp (`dpdp_consent_given_at`), retention policy, audit trail | Verified |
