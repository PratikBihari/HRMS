"use client";

import React, { useEffect, useState } from "react";
import { CalendarPlus, Check, X } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate } from "@/lib/formatters";

export default function LeavePage() {
  const { hasPermission, toast } = useAuth();
  const [types, setTypes] = useState<any[]>([]);
  const [balances, setBalances] = useState<any[]>([]);
  const [apps, setApps] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [applyOpen, setApplyOpen] = useState(false);
  const [form, setForm] = useState({
    leave_type_id: "",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date().toISOString().slice(0, 10),
    is_half_day: false,
    reason: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      const [t, b, a] = await Promise.all([
        apiRequest<any[]>("/leaves/types"),
        apiRequest<any[]>("/leaves/balances"),
        apiRequest<any[]>("/leaves/applications"),
      ]);
      setTypes(t);
      setBalances(b);
      setApps(a);
      if (t.length > 0 && !form.leave_type_id) {
        setForm((f) => ({ ...f, leave_type_id: t[0].id }));
      }
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleApply = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/leaves/applications", { method: "POST", body: JSON.stringify(form) });
      toast("Leave application submitted", "success");
      setApplyOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const handleDecide = async (id: string, decision: "APPROVE" | "REJECT") => {
    try {
      await apiRequest(`/leaves/applications/${id}/decide`, { method: "POST", body: JSON.stringify({ decision }) });
      toast(`Leave ${decision.toLowerCase()}d`, "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const handleCancel = async (id: string) => {
    try {
      await apiRequest(`/leaves/applications/${id}/cancel`, { method: "POST" });
      toast("Leave cancelled", "info");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const columns: Column<any>[] = [
    { key: "emp", header: "Employee", render: (r) => <span className="font-medium">{r.employee_name}</span> },
    { key: "type", header: "Leave Type", render: (r) => r.leave_type_name },
    { key: "dates", header: "Dates", render: (r) => `${formatISTDate(r.start_date)} → ${formatISTDate(r.end_date)}` },
    { key: "days", header: "Days", render: (r) => <span className="tabular-nums font-semibold">{r.days_count}</span> },
    { key: "reason", header: "Reason", render: (r) => <span className="max-w-xs truncate block">{r.reason}</span> },
    { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          {["PENDING", "LEVEL1_APPROVED"].includes(r.status) && hasPermission("leave:approve") && (
            <>
              <Button size="sm" onClick={() => handleDecide(r.id, "APPROVE")}><Check className="h-3.5 w-3.5" /></Button>
              <Button size="sm" variant="danger" onClick={() => handleDecide(r.id, "REJECT")}><X className="h-3.5 w-3.5" /></Button>
            </>
          )}
          {["PENDING", "LEVEL1_APPROVED", "APPROVED"].includes(r.status) && (
            <Button size="sm" variant="ghost" onClick={() => handleCancel(r.id)}>Cancel</Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Leave Management</h1>
            <p className="text-xs text-slate-500">Balances, accruals, holiday-aware duration, and multi-level approvals.</p>
          </div>
          <Button onClick={() => setApplyOpen(true)}><CalendarPlus className="h-4 w-4" /> Apply for Leave</Button>
        </div>

        {/* Balances */}
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {balances.map((b) => (
            <Card key={b.id}>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">{b.leave_type_name}</span>
                <Badge tone="info">{b.leave_type_code}</Badge>
              </div>
              <div className="mt-2 text-2xl font-bold tabular-nums">{b.available} <span className="text-xs font-normal text-slate-400">days</span></div>
              <div className="mt-1 text-[11px] text-slate-500">
                Quota {b.allocated} • Used {b.used} • Pending {b.pending}
              </div>
            </Card>
          ))}
        </div>

        <Card>
          <DataTable data={apps} columns={columns} loading={loading} searchPlaceholder="Search leave applications..." />
        </Card>
      </div>

      <Modal open={applyOpen} onClose={() => setApplyOpen(false)} title="Apply for Leave">
        <form onSubmit={handleApply} className="space-y-3">
          <Select label="Leave Type" value={form.leave_type_id} onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}>
            {types.map((t) => (
              <option key={t.id} value={t.id}>{t.name} ({t.code})</option>
            ))}
          </Select>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Start Date" type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            <Input label="End Date" type="date" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
          </div>
          <label className="flex items-center gap-2 text-xs font-medium">
            <input type="checkbox" checked={form.is_half_day} onChange={(e) => setForm({ ...form, is_half_day: e.target.checked })} />
            Half-Day Leave (0.5 day)
          </label>
          <Input label="Reason" required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="Reason for leave" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setApplyOpen(false)}>Cancel</Button>
            <Button type="submit">Submit Application</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
