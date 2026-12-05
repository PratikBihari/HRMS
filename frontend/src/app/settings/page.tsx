"use client";

import React, { useEffect, useState } from "react";
import { Play, Plus, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDateTime } from "@/lib/formatters";

export default function SettingsPage() {
  const { hasPermission, toast } = useAuth();
  const [tab, setTab] = useState<"org" | "rbac" | "workflows" | "audit">("org");
  const [orgData, setOrgData] = useState<any>(null);
  const [branches, setBranches] = useState<any[]>([]);
  const [departments, setDepartments] = useState<any[]>([]);
  const [rolesData, setRolesData] = useState<any>(null);
  const [workflows, setWorkflows] = useState<any>(null);
  const [audit, setAudit] = useState<any>(null);
  const [branchOpen, setBranchOpen] = useState(false);
  const [deptOpen, setDeptOpen] = useState(false);
  const [bForm, setBForm] = useState({ name: "", code: "", city: "", state: "Karnataka" });
  const [dForm, setDForm] = useState({ name: "", code: "", cost_center: "" });

  const load = async () => {
    try {
      const [org, br, dp] = await Promise.all([
        apiRequest("/organization/profile"),
        apiRequest<any[]>("/organization/branches"),
        apiRequest<any[]>("/organization/departments"),
      ]);
      setOrgData(org);
      setBranches(br);
      setDepartments(dp);
      if (hasPermission("users:read")) {
        setRolesData(await apiRequest("/organization/roles"));
      }
      if (hasPermission("workflows:manage")) {
        setWorkflows(await apiRequest("/workflows"));
      }
      if (hasPermission("audit:read")) {
        setAudit(await apiRequest("/organization/audit-logs"));
      }
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const addBranch = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/organization/branches", { method: "POST", body: JSON.stringify(bForm) });
    toast("Branch added", "success");
    setBranchOpen(false);
    load();
  };

  const addDept = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/organization/departments", { method: "POST", body: JSON.stringify(dForm) });
    toast("Department added", "success");
    setDeptOpen(false);
    load();
  };

  const runAllWorkflows = async () => {
    const res = await apiRequest<{ executed: number }>("/workflows/run-all", { method: "POST" });
    toast(`Executed ${res.executed} automation workflow(s)`, "success");
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">System Administration & Settings</h1>
            <p className="text-xs text-slate-500">Organization structure, RBAC permission matrix, automation workflows, DPDP Act 2023 & audit logs.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant={tab === "org" ? "primary" : "outline"} onClick={() => setTab("org")}>Organization</Button>
            {rolesData && <Button size="sm" variant={tab === "rbac" ? "primary" : "outline"} onClick={() => setTab("rbac")}>Roles & RBAC</Button>}
            {workflows && <Button size="sm" variant={tab === "workflows" ? "primary" : "outline"} onClick={() => setTab("workflows")}>Workflows</Button>}
            {audit && <Button size="sm" variant={tab === "audit" ? "primary" : "outline"} onClick={() => setTab("audit")}>Audit & Login Logs</Button>}
          </div>
        </div>

        {tab === "org" && orgData && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 text-sm font-semibold">Company Statutory Profile</h2>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div><span className="text-slate-400">Legal Name</span><div className="font-semibold">{orgData.organization?.legal_name}</div></div>
                <div><span className="text-slate-400">Plan / Strength</span><div className="font-semibold">{orgData.tenant?.plan} • {orgData.employee_strength} Staff</div></div>
                <div><span className="text-slate-400">GSTIN</span><div className="font-mono">{orgData.organization?.gstin || "—"}</div></div>
                <div><span className="text-slate-400">PAN / TAN</span><div className="font-mono">{orgData.organization?.pan || "—"} / {orgData.organization?.tan || "—"}</div></div>
                <div><span className="text-slate-400">PF Code</span><div className="font-mono">{orgData.organization?.pf_establishment_code || "—"}</div></div>
                <div><span className="text-slate-400">Compliance</span><div className="inline-flex items-center gap-1 text-emerald-600 font-semibold"><ShieldCheck className="h-3.5 w-3.5" /> DPDP Act 2023</div></div>
              </div>
            </Card>

            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Branches & Locations</h2>
                {hasPermission("organization:write") && <Button size="sm" variant="outline" onClick={() => setBranchOpen(true)}><Plus className="h-3.5 w-3.5" /> Add</Button>}
              </div>
              <div className="space-y-2">
                {branches.map((b) => (
                  <div key={b.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/60">
                    <div><span className="font-semibold">{b.name}</span> ({b.code})</div>
                    <span className="text-slate-500">{b.city}, {b.state}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="lg:col-span-2">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Departments & Cost Centers</h2>
                {hasPermission("organization:write") && <Button size="sm" variant="outline" onClick={() => setDeptOpen(true)}><Plus className="h-3.5 w-3.5" /> Add Department</Button>}
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {departments.map((d) => (
                  <div key={d.id} className="rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{d.name}</span>
                      <Badge tone="info">{d.employee_count} staff</Badge>
                    </div>
                    <div className="mt-1 font-mono text-slate-400">{d.code} • {d.cost_center || "CC"}</div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}

        {tab === "rbac" && rolesData && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {rolesData.roles.map((r: any) => (
              <Card key={r.id}>
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold">{r.name}</h3>
                  <Badge tone="info">Scope: {r.data_scope}</Badge>
                </div>
                <p className="mt-1 text-xs text-slate-500">{r.description}</p>
                <div className="mt-3 flex flex-wrap gap-1">
                  {r.permissions.slice(0, 12).map((p: string) => (
                    <span key={p} className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-slate-800">{p}</span>
                  ))}
                  {r.permissions.length > 12 && <Badge tone="neutral">+{r.permissions.length - 12} more</Badge>}
                </div>
              </Card>
            ))}
          </div>
        )}

        {tab === "workflows" && workflows && (
          <div className="space-y-6">
            <Card>
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Configured Automation Rules</h2>
                <Button size="sm" onClick={runAllWorkflows}><Play className="h-3.5 w-3.5" /> Execute All Now</Button>
              </div>
              <div className="space-y-2.5">
                {workflows.rules.map((w: any) => (
                  <div key={w.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <div>
                      <div className="font-semibold">{w.name}</div>
                      <div className="font-mono text-slate-400">{w.trigger_event} • Cron: {w.cron_schedule}</div>
                    </div>
                    <Badge tone={w.is_active ? "success" : "neutral"}>{w.is_active ? "ACTIVE" : "PAUSED"}</Badge>
                  </div>
                ))}
              </div>
            </Card>
            <Card>
              <h2 className="mb-3 text-sm font-semibold">Recent Workflow Execution Logs</h2>
              <div className="space-y-2">
                {workflows.logs.map((l: any) => (
                  <div key={l.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/60">
                    <span><span className="font-semibold">{l.trigger_event}:</span> {l.details}</span>
                    <Badge tone={statusTone(l.status)}>{l.items_processed} items</Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}

        {tab === "audit" && audit && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 text-sm font-semibold">Security Audit Trail</h2>
              <div className="max-h-96 space-y-2 overflow-y-auto">
                {audit.audit_logs.map((a: any) => (
                  <div key={a.id} className="rounded-xl border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-indigo-600">{a.action}</span>
                      <span className="text-slate-400">{formatISTDateTime(a.created_at)}</span>
                    </div>
                    <div className="mt-0.5 text-slate-500">{a.actor_email || "System"} • {a.resource_type}</div>
                  </div>
                ))}
              </div>
            </Card>
            <Card>
              <h2 className="mb-3 text-sm font-semibold">Login History</h2>
              <div className="max-h-96 space-y-2 overflow-y-auto">
                {audit.login_history.map((l: any) => (
                  <div key={l.id} className="flex items-center justify-between rounded-xl border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                    <div>
                      <div className="font-medium">{l.email}</div>
                      <div className="text-slate-400">{l.ip_address} • {formatISTDateTime(l.created_at)}</div>
                    </div>
                    <Badge tone={statusTone(l.status)}>{l.status}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}
      </div>

      <Modal open={branchOpen} onClose={() => setBranchOpen(false)} title="Add Branch">
        <form onSubmit={addBranch} className="space-y-3">
          <Input label="Branch Name" required value={bForm.name} onChange={(e) => setBForm({ ...bForm, name: e.target.value })} />
          <Input label="Code" required value={bForm.code} onChange={(e) => setBForm({ ...bForm, code: e.target.value.toUpperCase() })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="City" required value={bForm.city} onChange={(e) => setBForm({ ...bForm, city: e.target.value })} />
            <Input label="State" required value={bForm.state} onChange={(e) => setBForm({ ...bForm, state: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setBranchOpen(false)}>Cancel</Button>
            <Button type="submit">Add Branch</Button>
          </div>
        </form>
      </Modal>

      <Modal open={deptOpen} onClose={() => setDeptOpen(false)} title="Add Department">
        <form onSubmit={addDept} className="space-y-3">
          <Input label="Department Name" required value={dForm.name} onChange={(e) => setDForm({ ...dForm, name: e.target.value })} />
          <Input label="Code" required value={dForm.code} onChange={(e) => setDForm({ ...dForm, code: e.target.value.toUpperCase() })} />
          <Input label="Cost Center" value={dForm.cost_center} onChange={(e) => setDForm({ ...dForm, cost_center: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setDeptOpen(false)}>Cancel</Button>
            <Button type="submit">Add Department</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
