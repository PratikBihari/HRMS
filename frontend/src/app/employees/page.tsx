"use client";

import React, { useEffect, useState } from "react";
import { Download, Eye, Plus, Upload, UserCog } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest, downloadFileWithAuth } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate } from "@/lib/formatters";

export default function EmployeesPage() {
  const { hasPermission, toast } = useAuth();
  const [employees, setEmployees] = useState<any[]>([]);
  const [departments, setDepartments] = useState<any[]>([]);
  const [designations, setDesignations] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [deptFilter, setDeptFilter] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [selectedEmp, setSelectedEmp] = useState<any>(null);
  const [revealPii, setRevealPii] = useState(false);
  const [lifecycleOpen, setLifecycleOpen] = useState(false);
  const [lifecycleForm, setLifecycleForm] = useState({ action: "CONFIRM", effective_date: new Date().toISOString().slice(0, 10), notes: "" });

  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    work_email: "",
    phone: "",
    date_of_joining: new Date().toISOString().slice(0, 10),
    department_id: "",
    designation_id: "",
    branch_id: "",
    work_state: "Maharashtra",
    pan: "",
    aadhaar: "",
    ctc_annual: "1200000",
    employment_type: "FULL_TIME",
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const qs = deptFilter ? `?department_id=${deptFilter}&page_size=200` : "?page_size=200";
      const [empRes, dRes, desRes, bRes] = await Promise.all([
        apiRequest<{ items: any[] }>(`/employees${qs}`),
        apiRequest<any[]>("/organization/departments"),
        apiRequest<any[]>("/organization/designations"),
        apiRequest<any[]>("/organization/branches"),
      ]);
      setEmployees(empRes.items || []);
      setDepartments(dRes || []);
      setDesignations(desRes || []);
      setBranches(bRes || []);
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [deptFilter]);

  const openProfile = async (id: string, reveal = false) => {
    try {
      const detail = await apiRequest(`/employees/${id}?reveal_sensitive=${reveal}`);
      setSelectedEmp(detail);
      setRevealPii(reveal);
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/employees", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          department_id: form.department_id || null,
          designation_id: form.designation_id || null,
          branch_id: form.branch_id || null,
          ctc_annual: form.ctc_annual ? Number(form.ctc_annual) : null,
        }),
      });
      toast("Employee created and onboarded", "success");
      setAddOpen(false);
      loadAll();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleImportExcel = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiRequest<{ imported: number; skipped: number }>("/employees/import/excel", {
        method: "POST",
        body: fd,
      });
      toast(`Imported ${res.imported} employee(s), skipped ${res.skipped}`, "success");
      loadAll();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const handleLifecycle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEmp) return;
    try {
      await apiRequest(`/employees/${selectedEmp.id}/lifecycle`, {
        method: "POST",
        body: JSON.stringify(lifecycleForm),
      });
      toast(`Lifecycle action ${lifecycleForm.action} applied`, "success");
      setLifecycleOpen(false);
      openProfile(selectedEmp.id, revealPii);
      loadAll();
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const columns: Column<any>[] = [
    {
      key: "name",
      header: "Employee",
      render: (r) => (
        <div>
          <div className="font-semibold text-slate-900 dark:text-white">{r.full_name}</div>
          <div className="font-mono text-xs text-slate-500">{r.employee_code} • {r.work_email}</div>
        </div>
      ),
    },
    { key: "dept", header: "Department", render: (r) => r.department_name || "—" },
    { key: "desig", header: "Designation", render: (r) => r.designation_title || "—" },
    { key: "branch", header: "Branch", render: (r) => r.branch_name || r.work_location || "—" },
    { key: "doj", header: "Joining Date", render: (r) => formatISTDate(r.date_of_joining) },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Badge tone={statusTone(r.status)}>{r.status}</Badge>
          <span className="text-[11px] text-slate-400">{r.lifecycle_stage}</span>
        </div>
      ),
    },
    {
      key: "actions",
      header: "",
      render: (r) => (
        <Button variant="ghost" size="sm" onClick={() => openProfile(r.id, false)}>
          <Eye className="h-4 w-4" /> Profile
        </Button>
      ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Employee Management</h1>
            <p className="text-xs text-slate-500">Directory, encrypted statutory PII, bank details, lifecycle, and Excel import/export.</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" onClick={() => downloadFileWithAuth("/employees/export/excel", "ydm_employees.xlsx")}>
              <Download className="h-4 w-4" /> Export Excel
            </Button>
            {hasPermission("employees:write") && (
              <>
                <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-sm font-medium hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900">
                  <Upload className="h-4 w-4" /> Import Excel
                  <input type="file" accept=".xlsx" className="hidden" onChange={handleImportExcel} />
                </label>
                <Button onClick={() => setAddOpen(true)}>
                  <Plus className="h-4 w-4" /> Add Employee
                </Button>
              </>
            )}
          </div>
        </div>

        <Card>
          <DataTable
            data={employees}
            columns={columns}
            loading={loading}
            searchPlaceholder="Search by name, code, or email..."
            toolbarRight={
              <Select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} aria-label="Filter department">
                <option value="">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            }
          />
        </Card>
      </div>

      {/* Add Employee Modal */}
      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add New Employee" subtitle="Auto-generates Employee ID, ESS account & salary structure" maxWidth="max-w-2xl">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Input label="First Name" required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
            <Input label="Last Name" required value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
            <Input label="Work Email" type="email" required value={form.work_email} onChange={(e) => setForm({ ...form, work_email: e.target.value })} />
            <Input label="Phone (+91)" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            <Select label="Department" value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
              <option value="">Select Department</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </Select>
            <Select label="Designation" value={form.designation_id} onChange={(e) => setForm({ ...form, designation_id: e.target.value })}>
              <option value="">Select Designation</option>
              {designations.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
            </Select>
            <Select label="Branch" value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
              <option value="">Select Branch</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </Select>
            <Input label="Date of Joining" type="date" required value={form.date_of_joining} onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })} />
            <Input label="Annual CTC (INR)" type="number" value={form.ctc_annual} onChange={(e) => setForm({ ...form, ctc_annual: e.target.value })} />
            <Select label="Work State (PT)" value={form.work_state} onChange={(e) => setForm({ ...form, work_state: e.target.value })}>
              <option value="Maharashtra">Maharashtra</option>
              <option value="Karnataka">Karnataka</option>
              <option value="Haryana">Haryana</option>
              <option value="Telangana">Telangana</option>
            </Select>
            <Input label="PAN (Encrypted at rest)" value={form.pan} onChange={(e) => setForm({ ...form, pan: e.target.value.toUpperCase() })} placeholder="ABCDE1234F" />
            <Input label="Aadhaar (Encrypted at rest)" value={form.aadhaar} onChange={(e) => setForm({ ...form, aadhaar: e.target.value })} placeholder="12-digit number" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit">Create Employee</Button>
          </div>
        </form>
      </Modal>

      {/* Employee Profile Modal */}
      <Modal
        open={!!selectedEmp}
        onClose={() => setSelectedEmp(null)}
        title={selectedEmp ? `${selectedEmp.full_name} (${selectedEmp.employee_code})` : ""}
        subtitle={selectedEmp ? `${selectedEmp.designation_title || "Member"} • ${selectedEmp.department_name || "General"}` : ""}
        maxWidth="max-w-2xl"
      >
        {selectedEmp && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
              <div className="flex items-center gap-2">
                <Badge tone={statusTone(selectedEmp.status)}>{selectedEmp.status}</Badge>
                <Badge tone="info">{selectedEmp.lifecycle_stage}</Badge>
                <span className="text-xs text-slate-500">Tax Regime: {selectedEmp.tax_regime}</span>
              </div>
              <div className="flex gap-2">
                {hasPermission("employees:view_sensitive") && (
                  <Button size="sm" variant="outline" onClick={() => openProfile(selectedEmp.id, !revealPii)}>
                    {revealPii ? "Mask PII" : "Reveal Sensitive PII"}
                  </Button>
                )}
                {hasPermission("employees:write") && (
                  <Button size="sm" onClick={() => setLifecycleOpen(true)}>
                    <UserCog className="h-3.5 w-3.5" /> Lifecycle Action
                  </Button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div><span className="text-slate-400">Work Email:</span> <div className="font-medium">{selectedEmp.work_email}</div></div>
              <div><span className="text-slate-400">Phone:</span> <div className="font-medium">{selectedEmp.phone || "—"}</div></div>
              <div><span className="text-slate-400">PAN:</span> <div className="font-mono font-medium">{selectedEmp.pan || "—"}</div></div>
              <div><span className="text-slate-400">Aadhaar:</span> <div className="font-mono font-medium">{selectedEmp.aadhaar || "—"}</div></div>
              <div><span className="text-slate-400">UAN:</span> <div className="font-mono font-medium">{selectedEmp.uan_number || "—"}</div></div>
              <div><span className="text-slate-400">Work State:</span> <div className="font-medium">{selectedEmp.work_state}</div></div>
            </div>

            {selectedEmp.bank_details && (
              <div className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                <div className="mb-1 font-semibold">Bank Details ({selectedEmp.bank_details.payment_mode})</div>
                <div className="grid grid-cols-2 gap-2">
                  <span>Bank: {selectedEmp.bank_details.bank_name}</span>
                  <span>Account: <span className="font-mono">{selectedEmp.bank_details.account_number}</span></span>
                  <span>IFSC: <span className="font-mono">{selectedEmp.bank_details.ifsc_code}</span></span>
                </div>
              </div>
            )}

            {selectedEmp.employment_history?.length > 0 && (
              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase text-slate-400">Employment History</h4>
                <div className="space-y-1.5">
                  {selectedEmp.employment_history.map((h: any) => (
                    <div key={h.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/50">
                      <span className="font-medium">{h.event_type}</span>
                      <span className="text-slate-500">{formatISTDate(h.effective_date)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Lifecycle Action Modal */}
      <Modal open={lifecycleOpen} onClose={() => setLifecycleOpen(false)} title="Employee Lifecycle Action">
        <form onSubmit={handleLifecycle} className="space-y-3">
          <Select label="Action" value={lifecycleForm.action} onChange={(e) => setLifecycleForm({ ...lifecycleForm, action: e.target.value })}>
            <option value="CONFIRM">Confirm Probation</option>
            <option value="PROMOTE">Promote Employee</option>
            <option value="TRANSFER">Transfer Branch/Department</option>
            <option value="RESIGN">Record Resignation</option>
            <option value="EXIT_CLEARANCE">Complete Exit Clearance</option>
            <option value="TERMINATE">Terminate Employment</option>
          </Select>
          <Input label="Effective Date" type="date" required value={lifecycleForm.effective_date} onChange={(e) => setLifecycleForm({ ...lifecycleForm, effective_date: e.target.value })} />
          <Input label="Notes" value={lifecycleForm.notes} onChange={(e) => setLifecycleForm({ ...lifecycleForm, notes: e.target.value })} placeholder="Reason / remarks" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setLifecycleOpen(false)}>Cancel</Button>
            <Button type="submit">Apply Action</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
