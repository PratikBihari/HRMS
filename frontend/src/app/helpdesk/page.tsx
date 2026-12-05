"use client";

import React, { useEffect, useState } from "react";
import { LifeBuoy, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDateTime } from "@/lib/formatters";

export default function HelpdeskPage() {
  const { hasPermission, toast } = useAuth();
  const [tickets, setTickets] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ category: "PAYROLL", priority: "MEDIUM", subject: "", description: "" });

  const load = async () => {
    setLoading(true);
    try {
      setTickets(await apiRequest<any[]>("/helpdesk/tickets"));
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/helpdesk/tickets", { method: "POST", body: JSON.stringify(form) });
    toast("HR helpdesk ticket raised", "success");
    setOpen(false);
    load();
  };

  const resolveTicket = async (id: string) => {
    await apiRequest(`/helpdesk/tickets/${id}`, { method: "PATCH", body: JSON.stringify({ status: "RESOLVED" }) });
    toast("Ticket resolved", "success");
    load();
  };

  const cols: Column<any>[] = [
    { key: "num", header: "Ticket #", render: (r) => <span className="font-mono text-xs font-semibold">{r.ticket_number}</span> },
    { key: "emp", header: "Raised By", render: (r) => r.employee_name },
    { key: "subj", header: "Subject", render: (r) => <div><div className="font-medium">{r.subject}</div><div className="text-xs text-slate-400">{r.category}</div></div> },
    { key: "prio", header: "Priority", render: (r) => <Badge tone={r.priority === "URGENT" || r.priority === "HIGH" ? "danger" : "info"}>{r.priority}</Badge> },
    { key: "sla", header: "SLA Due", render: (r) => formatISTDateTime(r.sla_due_at) },
    { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
    {
      key: "act",
      header: "",
      render: (r) =>
        hasPermission("helpdesk:manage") && r.status !== "RESOLVED" && (
          <Button size="sm" variant="outline" onClick={() => resolveTicket(r.id)}>Resolve</Button>
        ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">HR Helpdesk & Requests</h1>
            <p className="text-xs text-slate-500">Employee HR queries, SLA tracking, prioritization, and ticket resolution.</p>
          </div>
          <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Raise Ticket</Button>
        </div>
        <Card>
          <DataTable data={tickets} columns={cols} loading={loading} searchPlaceholder="Search tickets..." />
        </Card>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Raise HR Support Ticket">
        <form onSubmit={createTicket} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Select label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="PAYROLL">Payroll & Form 16</option>
              <option value="LEAVE">Leave & Attendance</option>
              <option value="IT_ASSET">IT & Assets</option>
              <option value="POLICY">HR Policy</option>
            </Select>
            <Select label="Priority" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
              <option value="LOW">Low (48h SLA)</option>
              <option value="MEDIUM">Medium (24h SLA)</option>
              <option value="HIGH">High (12h SLA)</option>
              <option value="URGENT">Urgent (4h SLA)</option>
            </Select>
          </div>
          <Input label="Subject" required value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} />
          <Input label="Description" required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit"><LifeBuoy className="h-4 w-4" /> Submit Ticket</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
