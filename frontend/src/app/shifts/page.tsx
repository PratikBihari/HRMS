"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeftRight, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate } from "@/lib/formatters";

export default function ShiftsPage() {
  const { hasPermission, toast } = useAuth();
  const [shifts, setShifts] = useState<any[]>([]);
  const [assignments, setAssignments] = useState<any[]>([]);
  const [swaps, setSwaps] = useState<any[]>([]);
  const [swapOpen, setSwapOpen] = useState(false);
  const [swapForm, setSwapForm] = useState({ requested_shift_id: "", swap_date: new Date().toISOString().slice(0, 10), reason: "" });

  const load = async () => {
    try {
      const [s, a, sw] = await Promise.all([
        apiRequest<any[]>("/attendance/shifts"),
        apiRequest<any[]>("/attendance/shifts/assignments"),
        apiRequest<any[]>("/attendance/shifts/swaps"),
      ]);
      setShifts(s);
      setAssignments(a);
      setSwaps(sw);
      if (s.length > 0 && !swapForm.requested_shift_id) {
        setSwapForm((f) => ({ ...f, requested_shift_id: s[0].id }));
      }
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitSwap = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/attendance/shifts/swaps", { method: "POST", body: JSON.stringify(swapForm) });
      toast("Shift swap request submitted", "success");
      setSwapOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const decideSwap = async (id: string, decision: "approve" | "reject") => {
    await apiRequest(`/attendance/shifts/swaps/${id}/${decision}`, { method: "POST" });
    toast(`Shift swap ${decision}d`, "success");
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Shift & Roster Management</h1>
            <p className="text-xs text-slate-500">Day, morning, night & rotational shifts, weekly offs, and shift swap approvals.</p>
          </div>
          <Button onClick={() => setSwapOpen(true)}><ArrowLeftRight className="h-4 w-4" /> Request Shift Change</Button>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {shifts.map((s) => (
            <Card key={s.id}>
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">{s.name}</h3>
                <Badge tone="info">{s.code}</Badge>
              </div>
              <div className="mt-2 font-mono text-lg font-bold">{String(s.start_time).slice(0, 5)} – {String(s.end_time).slice(0, 5)}</div>
              <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] text-slate-500">
                <span>Grace: {s.grace_minutes}m</span>
                <span>• Break: {s.break_minutes}m</span>
                {s.is_night_shift && <Badge tone="warning">Night Shift</Badge>}
                {s.is_rotational && <Badge tone="neutral">Rotational</Badge>}
              </div>
            </Card>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-sm font-semibold">Active Roster Assignments</h2>
            <div className="space-y-2">
              {assignments.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                  <div>
                    <div className="font-semibold">{a.employee_name}</div>
                    <div className="text-slate-400">From {formatISTDate(a.effective_from)}</div>
                  </div>
                  <Badge tone="info">{a.shift_name} ({String(a.start_time).slice(0, 5)}–{String(a.end_time).slice(0, 5)})</Badge>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 text-sm font-semibold">Shift Swap Requests</h2>
            <div className="space-y-2">
              {swaps.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-400">No shift change requests yet.</p>
              ) : (
                swaps.map((sw) => (
                  <div key={sw.id} className="flex items-center justify-between rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <div>
                      <div className="font-semibold">{formatISTDate(sw.swap_date)}</div>
                      <div className="text-slate-500">{sw.reason}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={statusTone(sw.status)}>{sw.status}</Badge>
                      {sw.status === "PENDING" && hasPermission("shifts:write") && (
                        <>
                          <Button size="sm" onClick={() => decideSwap(sw.id, "approve")}>Approve</Button>
                          <Button size="sm" variant="danger" onClick={() => decideSwap(sw.id, "reject")}>Reject</Button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>

      <Modal open={swapOpen} onClose={() => setSwapOpen(false)} title="Request Shift Change / Swap">
        <form onSubmit={submitSwap} className="space-y-3">
          <Select label="Requested Shift" value={swapForm.requested_shift_id} onChange={(e) => setSwapForm({ ...swapForm, requested_shift_id: e.target.value })}>
            {shifts.map((s) => <option key={s.id} value={s.id}>{s.name} ({String(s.start_time).slice(0, 5)})</option>)}
          </Select>
          <Input label="Effective Date" type="date" required value={swapForm.swap_date} onChange={(e) => setSwapForm({ ...swapForm, swap_date: e.target.value })} />
          <Input label="Reason" required value={swapForm.reason} onChange={(e) => setSwapForm({ ...swapForm, reason: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setSwapOpen(false)}>Cancel</Button>
            <Button type="submit">Submit</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
