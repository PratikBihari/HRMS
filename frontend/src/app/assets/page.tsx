"use client";

import React, { useEffect, useState } from "react";
import { Plus, RotateCcw, UserCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR } from "@/lib/formatters";

export default function AssetsPage() {
  const { hasPermission, toast } = useAuth();
  const [assets, setAssets] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [addOpen, setAddOpen] = useState(false);
  const [assignTarget, setAssignTarget] = useState<any>(null);
  const [assignEmpId, setAssignEmpId] = useState("");
  const [form, setForm] = useState({ asset_tag: "", name: "", category: "LAPTOP", brand_model: "", serial_number: "", purchase_cost_inr: "" });

  const load = async () => {
    setLoading(true);
    try {
      const a = await apiRequest<any[]>("/assets");
      setAssets(a);
      if (hasPermission("assets:write")) {
        const emps = await apiRequest<{ items: any[] }>("/employees?page_size=200");
        setEmployees(emps.items || []);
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

  const createAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/assets", {
      method: "POST",
      body: JSON.stringify({ ...form, purchase_cost_inr: form.purchase_cost_inr ? Number(form.purchase_cost_inr) : null }),
    });
    toast("Asset registered", "success");
    setAddOpen(false);
    load();
  };

  const assignAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTarget || !assignEmpId) return;
    await apiRequest(`/assets/${assignTarget.id}/assign`, {
      method: "POST",
      body: JSON.stringify({ employee_id: assignEmpId, assigned_date: new Date().toISOString().slice(0, 10) }),
    });
    toast("Asset allocated to employee", "success");
    setAssignTarget(null);
    load();
  };

  const returnAsset = async (id: string) => {
    await apiRequest(`/assets/${id}/return`, { method: "POST" });
    toast("Asset returned to inventory", "info");
    load();
  };

  const cols: Column<any>[] = [
    { key: "tag", header: "Asset Tag", render: (r) => <span className="font-mono text-xs font-semibold">{r.asset_tag}</span> },
    { key: "name", header: "Asset", render: (r) => <div><div className="font-medium">{r.name}</div><div className="text-xs text-slate-400">{r.brand_model}</div></div> },
    { key: "cat", header: "Category", render: (r) => <Badge tone="neutral">{r.category}</Badge> },
    { key: "cost", header: "Cost", render: (r) => r.purchase_cost_inr ? formatINR(r.purchase_cost_inr) : "—" },
    { key: "assigned", header: "Assigned To", render: (r) => r.assigned_to_name || "Unassigned" },
    { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
    {
      key: "act",
      header: "",
      render: (r) =>
        hasPermission("assets:write") && (
          <div className="flex gap-1.5">
            {r.status === "AVAILABLE" && (
              <Button size="sm" variant="outline" onClick={() => setAssignTarget(r)}><UserCheck className="h-3.5 w-3.5" /> Assign</Button>
            )}
            {r.status === "ASSIGNED" && (
              <Button size="sm" variant="outline" onClick={() => returnAsset(r.id)}><RotateCcw className="h-3.5 w-3.5" /> Return</Button>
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
            <h1 className="text-xl font-bold tracking-tight">Asset Management</h1>
            <p className="text-xs text-slate-500">Laptops, mobile devices, software licenses, allocation & return tracking.</p>
          </div>
          {hasPermission("assets:write") && (
            <Button onClick={() => setAddOpen(true)}><Plus className="h-4 w-4" /> Register Asset</Button>
          )}
        </div>
        <Card>
          <DataTable data={assets} columns={cols} loading={loading} searchPlaceholder="Search assets by tag, name, or assignee..." />
        </Card>
      </div>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Register New Asset">
        <form onSubmit={createAsset} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Input label="Asset Tag" required value={form.asset_tag} onChange={(e) => setForm({ ...form, asset_tag: e.target.value })} placeholder="YDM-LAP-009" />
            <Select label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="LAPTOP">Laptop</option>
              <option value="DESKTOP">Desktop</option>
              <option value="MOBILE">Mobile Device</option>
              <option value="LICENSE">Software License</option>
            </Select>
          </div>
          <Input label="Asset Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Brand / Model" value={form.brand_model} onChange={(e) => setForm({ ...form, brand_model: e.target.value })} />
            <Input label="Purchase Cost (INR)" type="number" value={form.purchase_cost_inr} onChange={(e) => setForm({ ...form, purchase_cost_inr: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit">Save Asset</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!assignTarget} onClose={() => setAssignTarget(null)} title={`Assign ${assignTarget?.name || ""}`}>
        <form onSubmit={assignAsset} className="space-y-3">
          <Select label="Select Employee" required value={assignEmpId} onChange={(e) => setAssignEmpId(e.target.value)}>
            <option value="">Choose employee...</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAssignTarget(null)}>Cancel</Button>
            <Button type="submit">Allocate</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
