# YDM HRMS — Database Entity-Relationship (ER) Diagram & Schema Design

All tables reside in PostgreSQL with `UUID` primary keys, `created_at` / `updated_at` (`TIMESTAMPTZ` in UTC, displayed in `Asia/Kolkata`), `deleted_at` for soft deletion where appropriate, foreign key constraints, and composite indexes beginning with `tenant_id`.

## ER Diagram (Mermaid)

```mermaid
erDiagram
    tenants ||--o{ organizations : owns
    tenants ||--o{ subscriptions : has
    tenants ||--o{ invoices : billed
    tenants ||--o{ users : contains
    tenants ||--o{ roles : defines
    tenants ||--o{ branches : has
    tenants ||--o{ departments : has
    tenants ||--o{ designations : has
    tenants ||--o{ employees : employs

    organizations ||--o{ branches : manages
    departments ||--o{ employees : groups
    designations ||--o{ employees : classifies
    branches ||--o{ employees : locates
    users ||--o| employees : linked_to
    users ||--o{ user_roles : assigned
    roles ||--o{ user_roles : granted
    roles ||--o{ role_permissions : has
    permissions ||--o{ role_permissions : maps
    users ||--o{ user_sessions : authenticates
    users ||--o{ login_histories : logs

    employees ||--o{ employee_documents : uploads
    employees ||--o| employee_bank_details : holds
    employees ||--o{ employee_employment_history : records
    employees ||--o{ attendance : logs
    employees ||--o{ attendance_corrections : requests
    employees ||--o{ leave_balances : accrues
    employees ||--o{ leave_applications : submits
    employees ||--o{ shift_assignments : scheduled
    employees ||--o{ salary_structures : assigned
    employees ||--o{ payroll_records : paid
    employees ||--o{ reimbursements : claims
    employees ||--o{ asset_assignments : uses
    employees ||--o{ performance_reviews : evaluated
    employees ||--o{ goals : owns
    employees ||--o{ training_enrollments : attends
    employees ||--o{ helpdesk_tickets : raises

    leave_types ||--o{ leave_policies : configures
    leave_types ||--o{ leave_balances : tracks
    leave_types ||--o{ leave_applications : categorizes
    shifts ||--o{ shift_assignments : schedules

    salary_structures ||--o{ salary_components : contains
    payroll_runs ||--o{ payroll_records : produces
    payroll_records ||--o| payslips : generates

    recruitment_jobs ||--o{ candidates : attracts
    candidates ||--o{ interviews : attends
    assets ||--o{ asset_assignments : tracked_in
    training_programs ||--o{ training_enrollments : enrolls
```

## Core Table Groups (45+ Normalized Tables)

1. **Multi-Tenancy & Billing:**
   - `tenants` (`id`, `slug`, `name`, `status`, `plan`, `timezone`, `currency`, `dpdp_retention_days`)
   - `organizations` (`id`, `tenant_id`, `legal_name`, `gstin`, `pan`, `tan`, `pf_code`, `esi_code`, `logo_url`, `primary_color`, `address`)
   - `business_units`, `branches`, `departments`, `designations`
   - `subscriptions`, `invoices`, `system_settings`

2. **Identity, Sessions & RBAC:**
   - `users` (`id`, `tenant_id`, `email`, `password_hash`, `is_active`, `is_verified`, `mfa_enabled`, `mfa_secret_enc`, `failed_attempts`, `locked_until`, `google_sub`)
   - `user_sessions` (`id`, `user_id`, `tenant_id`, `refresh_token_hash`, `device_info`, `ip_address`, `expires_at`, `revoked_at`)
   - `login_histories`, `verification_tokens`
   - `roles`, `permissions`, `role_permissions`, `user_roles` (including `department_scope_id`, `branch_scope_id`)

3. **Employee Lifecycle & Sensitive PII:**
   - `employees` (`id`, `tenant_id`, `user_id`, `employee_code`, `first_name`, `last_name`, `work_email`, `phone`, `dob`, `gender`, `branch_id`, `department_id`, `designation_id`, `manager_id`, `employment_type`, `lifecycle_stage`, `status`, `date_of_joining`, `probation_end_date`, `confirmation_date`, `exit_date`, `pan_enc`, `aadhaar_enc`, `uan_number`, `esi_number`, `emergency_contacts`, `education`, `experience`)
   - `employee_bank_details` (`employee_id`, `account_holder`, `bank_name`, `account_number_enc`, `ifsc_code_enc`, `branch_name`)
   - `employee_documents` (`id`, `tenant_id`, `employee_id`, `doc_type`, `title`, `file_key`, `version`, `expiry_date`, `is_confidential`)
   - `employee_employment_history` (`id`, `tenant_id`, `employee_id`, `event_type`, `effective_date`, `from_data`, `to_data`, `notes`)

4. **Time, Attendance, Leave & Shifts:**
   - `attendance` (`id`, `tenant_id`, `employee_id`, `date`, `check_in`, `check_out`, `break_minutes`, `work_minutes`, `overtime_minutes`, `status`, `source`, `gps_lat`, `gps_lng`, `is_late`, `is_early_exit`)
   - `attendance_corrections`, `holidays`
   - `leave_types`, `leave_policies`, `leave_balances`, `leave_applications`
   - `shifts`, `shift_assignments`, `shift_swap_requests`

5. **Indian Payroll & Compensation:**
   - `salary_structures` (`id`, `tenant_id`, `name`, `ctc_annual`, `effective_from`, `components_json`)
   - `salary_components` (`id`, `tenant_id`, `code`, `name`, `component_type`, `calc_type`, `value`, `is_taxable`, `is_pf_applicable`, `is_esi_applicable`)
   - `payroll_statutory_rules` (`id`, `tenant_id`, `rule_type`, `state`, `effective_from`, `config_json`)
   - `employee_loans` (`id`, `tenant_id`, `employee_id`, `principal`, `monthly_emi`, `remaining_balance`, `status`)
   - `payroll_runs` (`id`, `tenant_id`, `month`, `year`, `status`, `total_gross`, `total_deductions`, `total_net`, `processed_by`, `approved_by`)
   - `payroll_records` (`id`, `tenant_id`, `payroll_run_id`, `employee_id`, `working_days`, `lop_days`, `earnings_json`, `deductions_json`, `employer_contrib_json`, `gross_pay`, `total_deductions`, `net_pay`, `is_on_hold`, `hold_reason`)
   - `payslips` (`id`, `tenant_id`, `payroll_record_id`, `employee_id`, `month`, `year`, `pdf_key`, `generated_at`)
   - `full_and_final_settlements`

6. **Talent, Performance, Operations & Governance:**
   - `recruitment_jobs`, `candidates`, `interviews`
   - `performance_cycles`, `goals`, `performance_reviews`
   - `reimbursements`, `assets`, `asset_assignments`
   - `training_programs`, `training_enrollments`
   - `helpdesk_tickets`, `ticket_comments`
   - `announcements`, `announcement_reads`, `notifications`, `notification_preferences`, `workflow_rules`, `workflow_logs`, `audit_logs`
