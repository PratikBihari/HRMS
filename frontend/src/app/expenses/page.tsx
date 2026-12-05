"use client";

import React, { useEffect, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR, formatISTDate } from "@/lib/formatters";

export default function ExpensesPage() {
  const { hasPermission, toast } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ category: "TRAVEL", title: "", expense_date: new Date().toISOString().slice(0, 10), amount_inr: "", description: "" });

  const load = async () => {
    setLoading(true);
    try {
      setItems(await apiRequest<any[]>("/expenses"));
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/expenses", { method: "POST", body: JSON.stringify({ ...form, amount_inr: Number(form.amount_inr) }) });
      toast("Expense claim submitted", "success");
      setOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const decide = async (id: string, act: "approve" | "reject" | "pay") => {
    await apiRequest(`/expenses/${id}/${act}`, { method: "POST" });
    toast(`Expense ${act} processed`, "success");
    load();
  };

  const cols: Column<any>[] = [
    { key: "emp", header: "Employee", render: (r) => <span className="font-medium">{r.employee_name}</span> },
    { key: "cat", header: "Category", render: (r) => <Badge tone="neutral">{r.category}</Badge> },
    { key: "title", header: "Description", render: (r) => <div><div className="font-medium">{r.title}</div><div className="text-xs text-slate-400">{r.description}</div></div> },
    { key: "date", header: "Date", render: (r) => formatISTDate(r.expense_date) },
    { key: "amt", header: "Amount", render: (r) => <span className="tabular-nums font-semibold">{formatINR(r.amount_inr)}</span> },
    { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
    {
      key: "act",
      header: "",
      render: (r) =>
        hasPermission("expenses:approve") && (
          <div className="flex gap-1.5">
            {r.status === "PENDING" && (
              <>
                <Button size="sm" onClick={() => decide(r.id, "approve")}><Check className="h-3.5 w-3.5" /></Button>
                <Button size="sm" variant="danger" onClick={() => decide(r.id, "reject")}><X className="h-3.5 w-3.5" /></Button>
              </>
            )}
            {r.status === "APPROVED" && <Button size="sm" variant="outline" onClick={() => decide(r.id, "pay")}>Mark Paid</Button>}
          </div>
        ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Expense & Reimbursement Management</h1>
            <p className="text-xs text-slate-500">Travel, food, accommodation claims with INR approvals and payroll reimbursement integration.</p>
          </div>
          <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Submit Claim</Button>
        </div>
        <Card>
          <DataTable data={items} columns={cols} loading={loading} searchPlaceholder="Search expense claims..." />
        </Card>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Submit Expense Claim">
        <form onSubmit={submit} className="space-y-3">
          <Select label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
            <option value="TRAVEL">Travel</option>
            <option value="FOOD">Food</option>
            <option value="ACCOMMODATION">Accommodation</option>
            <option value="TRANSPORT">Transportation</option>
            <option value="OTHER">Other</option>
          </Select>
          <Input label="Title" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Expense Date" type="date" required value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} />
            <Input label="Amount (INR)" type="number" step="0.01" required value={form.amount_inr} onChange={(e) => setForm({ ...form, amount_inr: e.target.value })} />
          </div>
          <Input label="Notes" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Submit Claim</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
