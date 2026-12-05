"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, PauseCircle, PlayCircle, Plus, Calculator } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest, downloadFileWithAuth } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR, formatISTDate } from "@/lib/formatters";

export default function PayrollPage() {
  const { hasPermission, toast } = useAuth();
  const canProcess = hasPermission("payroll:process");
  const canApprove = hasPermission("payroll:approve");

  const [tab, setTab] = useState<"runs" | "payslips" | "rules" | "fnf">(canProcess ? "runs" : "payslips");
  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRun, setSelectedRun] = useState<any>(null);
  const [payslips, setPayslips] = useState<any[]>([]);
  const [rules, setRules] = useState<any[]>([]);
  const [fnfs, setFnfs] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [year, setYear] = useState(new Date().getFullYear());
  const [fnfOpen, setFnfOpen] = useState(false);
  const [fnfForm, setFnfForm] = useState({ employee_id: "", last_working_date: new Date().toISOString().slice(0, 10), deductions_and_recoveries: "0" });

  const load = async () => {
    try {
      const slips = await apiRequest<any[]>("/payroll/payslips");
      setPayslips(slips);
      if (canProcess) {
        const [r, sr, f, emps] = await Promise.all([
          apiRequest<any[]>("/payroll/runs"),
          apiRequest<any[]>("/payroll/statutory-rules"),
          apiRequest<any[]>("/payroll/fnf"),
          apiRequest<{ items: any[] }>("/employees?page_size=200"),
        ]);
        setRuns(r);
        setRules(sr);
        setFnfs(f);
        setEmployees(emps.items || []);
        if (r.length > 0 && !selectedRun) {
          const detail = await apiRequest(`/payroll/runs/${r[0].id}`);
          setSelectedRun(detail);
        }
      }
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, [canProcess]);

  const previewPayroll = async () => {
    try {
      const detail = await apiRequest("/payroll/runs/preview", {
        method: "POST",
        body: JSON.stringify({ month: Number(month), year: Number(year) }),
      });
      setSelectedRun(detail);
      toast(`Payroll preview computed for ${month}/${year}`, "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const approveRun = async (runId: string) => {
    try {
      await apiRequest(`/payroll/runs/${runId}/approve`, { method: "POST" });
      toast("Payroll finalized & PDF payslips generated!", "success");
      const detail = await apiRequest(`/payroll/runs/${runId}`);
      setSelectedRun(detail);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const toggleHold = async (recId: string, hold: boolean) => {
    try {
      await apiRequest(`/payroll/records/${recId}/hold`, {
        method: "PATCH",
        body: JSON.stringify({ is_on_hold: hold, hold_reason: hold ? "Pending compliance check" : null }),
      });
      toast(hold ? "Salary placed on hold" : "Salary released", "info");
      if (selectedRun?.run?.id) {
        setSelectedRun(await apiRequest(`/payroll/runs/${selectedRun.run.id}`));
      }
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const calcFnf = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/payroll/fnf", {
        method: "POST",
        body: JSON.stringify({
          employee_id: fnfForm.employee_id,
          last_working_date: fnfForm.last_working_date,
          deductions_and_recoveries: Number(fnfForm.deductions_and_recoveries || 0),
        }),
      });
      toast("Full & Final settlement calculated", "success");
      setFnfOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const slipCols: Column<any>[] = [
    { key: "num", header: "Payslip #", render: (r) => <span className="font-mono text-xs font-semibold">{r.payslip_number}</span> },
    { key: "emp", header: "Employee", render: (r) => <div><div className="font-medium">{r.employee_name}</div><div className="text-xs text-slate-400">{r.employee_code}</div></div> },
    { key: "period", header: "Period", render: (r) => `${String(r.month).padStart(2, "0")}/${r.year}` },
    { key: "gross", header: "Gross", render: (r) => <span className="tabular-nums">{formatINR(r.gross_pay)}</span> },
    { key: "ded", header: "Deductions", render: (r) => <span className="tabular-nums text-rose-600">{formatINR(r.total_deductions)}</span> },
    { key: "net", header: "Net Pay", render: (r) => <span className="tabular-nums font-bold text-emerald-600">{formatINR(r.net_pay)}</span> },
    {
      key: "dl",
      header: "",
      render: (r) => (
        <Button size="sm" variant="outline" onClick={() => downloadFileWithAuth(`/payroll/payslips/${r.id}/pdf`, `${r.payslip_number}.pdf`)}>
          <Download className="h-3.5 w-3.5" /> PDF
        </Button>
      ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Indian Payroll Management (INR ₹)</h1>
            <p className="text-xs text-slate-500">Configurable PF, ESI, Professional Tax, TDS (New/Old), Gratuity, Bank Statements & PDF Payslips.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {canProcess && (
              <>
                <Button variant={tab === "runs" ? "primary" : "outline"} size="sm" onClick={() => setTab("runs")}>Payroll Runs</Button>
                <Button variant={tab === "rules" ? "primary" : "outline"} size="sm" onClick={() => setTab("rules")}>Statutory Rules</Button>
                <Button variant={tab === "fnf" ? "primary" : "outline"} size="sm" onClick={() => setTab("fnf")}>F&F Settlements</Button>
              </>
            )}
            <Button variant={tab === "payslips" ? "primary" : "outline"} size="sm" onClick={() => setTab("payslips")}>Payslips</Button>
          </div>
        </div>

        {tab === "runs" && canProcess && (
          <div className="space-y-6">
            <Card>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div className="flex flex-wrap items-end gap-3">
                  <Select label="Month" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                      <option key={m} value={m}>{new Date(2026, m - 1, 1).toLocaleString("en-IN", { month: "long" })}</option>
                    ))}
                  </Select>
                  <Input label="Year" type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="w-24" />
                  <Button onClick={previewPayroll}><PlayCircle className="h-4 w-4" /> Preview / Recompute Payroll</Button>
                </div>

                {selectedRun?.run && (
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={statusTone(selectedRun.run.status)}>{selectedRun.run.status}</Badge>
                    {selectedRun.run.status !== "PAID" && canApprove && (
                      <Button onClick={() => approveRun(selectedRun.run.id)}>
                        <CheckCircle2 className="h-4 w-4" /> Approve & Finalize
                      </Button>
                    )}
                    {canApprove && (
                      <Button
                        variant="outline"
                        onClick={() => downloadFileWithAuth(`/payroll/runs/${selectedRun.run.id}/bank-statement`, `bank_transfer_${selectedRun.run.year}_${selectedRun.run.month}.csv`)}
                      >
                        <Download className="h-4 w-4" /> Bank CSV
                      </Button>
                    )}
                  </div>
                )}
              </div>

              {selectedRun?.run && (
                <div className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-4 dark:border-slate-800">
                  <div><div className="text-xs text-slate-400">Period</div><div className="text-lg font-bold">{selectedRun.run.month}/{selectedRun.run.year}</div></div>
                  <div><div className="text-xs text-slate-400">Total Gross</div><div className="text-lg font-bold tabular-nums">{formatINR(selectedRun.run.total_gross)}</div></div>
                  <div><div className="text-xs text-slate-400">Total Deductions</div><div className="text-lg font-bold tabular-nums text-rose-600">{formatINR(selectedRun.run.total_deductions)}</div></div>
                  <div><div className="text-xs text-slate-400">Net Payable</div><div className="text-lg font-bold tabular-nums text-emerald-600">{formatINR(selectedRun.run.total_net)}</div></div>
                </div>
              )}
            </Card>

            {selectedRun?.records && (
              <Card>
                <h2 className="mb-3 text-sm font-semibold">Employee Payroll Register</h2>
                <DataTable<any>
                  data={selectedRun.records}
                  columns={[
                    { key: "emp", header: "Employee", render: (r: any) => <div><div className="font-medium">{r.employee_name}</div><div className="font-mono text-xs text-slate-400">{r.employee_code}</div></div> },
                    { key: "days", header: "Paid / LOP", render: (r: any) => `${r.paid_days} / ${r.lop_days}` },
                    { key: "gross", header: "Gross Pay", render: (r: any) => <span className="tabular-nums">{formatINR(r.gross_pay)}</span> },
                    { key: "pf", header: "EPF", render: (r: any) => <span className="tabular-nums">{formatINR(r.deductions?.["Provident Fund (EPF)"] || 0)}</span> },
                    { key: "pt", header: "PT", render: (r: any) => <span className="tabular-nums">{formatINR(r.deductions?.["Professional Tax"] || 0)}</span> },
                    { key: "tds", header: "TDS", render: (r: any) => <span className="tabular-nums">{formatINR(r.deductions?.["Income Tax (TDS)"] || 0)}</span> },
                    { key: "net", header: "Net Pay", render: (r: any) => <span className="tabular-nums font-bold text-emerald-600">{formatINR(r.net_pay)}</span> },
                    {
                      key: "hold",
                      header: "Status",
                      render: (r: any) => (
                        <div className="flex items-center gap-2">
                          <Badge tone={r.is_on_hold ? "warning" : "success"}>{r.is_on_hold ? "ON HOLD" : "READY"}</Badge>
                          {selectedRun.run.status !== "PAID" && canApprove && (
                            <Button size="sm" variant="ghost" onClick={() => toggleHold(r.id, !r.is_on_hold)}>
                              <PauseCircle className="h-3.5 w-3.5" /> {r.is_on_hold ? "Release" : "Hold"}
                            </Button>
                          )}
                        </div>
                      ),
                    },
                  ]}
                />
              </Card>
            )}
          </div>
        )}

        {tab === "payslips" && (
          <Card>
            <DataTable data={payslips} columns={slipCols} searchPlaceholder="Search payslips..." />
          </Card>
        )}

        {tab === "rules" && canProcess && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {rules.map((r) => (
              <Card key={r.id}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge tone="info">{r.rule_type}</Badge>
                    <span className="text-xs font-semibold">State: {r.state}</span>
                  </div>
                  <span className="text-xs text-slate-400">Effective {formatISTDate(r.effective_from)}</span>
                </div>
                <pre className="mt-3 overflow-x-auto rounded-xl bg-slate-50 p-3 font-mono text-[11px] text-slate-700 dark:bg-slate-950 dark:text-slate-300">
                  {JSON.stringify(r.config_json, null, 2)}
                </pre>
              </Card>
            ))}
          </div>
        )}

        {tab === "fnf" && canProcess && (
          <Card>
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Full & Final Settlements</h2>
              {canApprove && <Button size="sm" onClick={() => setFnfOpen(true)}><Calculator className="h-4 w-4" /> Compute F&F</Button>}
            </div>
            <DataTable
              data={fnfs}
              columns={[
                { key: "emp", header: "Employee", render: (r) => r.employee_label },
                { key: "lwd", header: "Last Working Day", render: (r) => formatISTDate(r.last_working_date) },
                { key: "sal", header: "Pending Salary", render: (r) => formatINR(r.pending_salary) },
                { key: "grat", header: "Gratuity", render: (r) => formatINR(r.gratuity_amount) },
                { key: "net", header: "Net Settlement", render: (r) => <span className="font-bold text-emerald-600">{formatINR(r.net_settlement)}</span> },
                { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
              ]}
            />
          </Card>
        )}
      </div>

      <Modal open={fnfOpen} onClose={() => setFnfOpen(false)} title="Compute Full & Final Settlement">
        <form onSubmit={calcFnf} className="space-y-3">
          <Select label="Employee" required value={fnfForm.employee_id} onChange={(e) => setFnfForm({ ...fnfForm, employee_id: e.target.value })}>
            <option value="">Select Employee</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
          </Select>
          <Input label="Last Working Date" type="date" required value={fnfForm.last_working_date} onChange={(e) => setFnfForm({ ...fnfForm, last_working_date: e.target.value })} />
          <Input label="Recoveries / Deductions (INR)" type="number" value={fnfForm.deductions_and_recoveries} onChange={(e) => setFnfForm({ ...fnfForm, deductions_and_recoveries: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setFnfOpen(false)}>Cancel</Button>
            <Button type="submit">Calculate Settlement</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
