"use client";

import React, { useEffect, useState } from "react";
import { Check, Clock, Coffee, MapPin, Plus, X } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate, formatISTDateTime } from "@/lib/formatters";

export default function AttendancePage() {
  const { hasPermission, toast } = useAuth();
  const [records, setRecords] = useState<any[]>([]);
  const [corrections, setCorrections] = useState<any[]>([]);
  const [holidays, setHolidays] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [corrOpen, setCorrOpen] = useState(false);
  const [source, setSource] = useState("WEB");
  const [corrForm, setCorrForm] = useState({
    date: new Date().toISOString().slice(0, 10),
    requested_check_in: `${new Date().toISOString().slice(0, 10)}T09:30`,
    requested_check_out: `${new Date().toISOString().slice(0, 10)}T18:30`,
    reason: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      const [recs, corrs, hols] = await Promise.all([
        apiRequest<any[]>("/attendance/records"),
        apiRequest<any[]>("/attendance/corrections"),
        apiRequest<any[]>("/attendance/holidays"),
      ]);
      setRecords(recs);
      setCorrections(corrs);
      setHolidays(hols);
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCheckIn = async () => {
    try {
      let gps: any = {};
      if (source === "GPS" && typeof navigator !== "undefined" && navigator.geolocation) {
        gps = await new Promise((resolve) => {
          navigator.geolocation.getCurrentPosition(
            (pos) => resolve({ gps_lat: pos.coords.latitude, gps_lng: pos.coords.longitude }),
            () => resolve({ gps_lat: 12.9716, gps_lng: 77.5946 }),
            { timeout: 3000 }
          );
        });
      }
      await apiRequest("/attendance/check-in", { method: "POST", body: JSON.stringify({ source, ...gps }) });
      toast(`Checked in via ${source}`, "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const handleCheckOut = async () => {
    try {
      await apiRequest("/attendance/check-out", { method: "POST" });
      toast("Checked out successfully", "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const handleBreak = async () => {
    try {
      const res = await apiRequest<{ state: string; break_minutes: number }>("/attendance/break/toggle", { method: "POST" });
      toast(`Break status: ${res.state} (${res.break_minutes} mins)`, "info");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/attendance/corrections", {
        method: "POST",
        body: JSON.stringify({
          date: corrForm.date,
          requested_check_in: new Date(corrForm.requested_check_in).toISOString(),
          requested_check_out: new Date(corrForm.requested_check_out).toISOString(),
          reason: corrForm.reason,
        }),
      });
      toast("Attendance correction submitted", "success");
      setCorrOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const reviewCorrection = async (id: string, statusVal: "APPROVED" | "REJECTED") => {
    try {
      await apiRequest(`/attendance/corrections/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ status: statusVal }),
      });
      toast(`Correction ${statusVal.toLowerCase()}`, "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const columns: Column<any>[] = [
    { key: "emp", header: "Employee", render: (r) => <div><div className="font-medium">{r.employee_name}</div><div className="font-mono text-xs text-slate-400">{r.employee_code}</div></div> },
    { key: "date", header: "Date", render: (r) => formatISTDate(r.date) },
    { key: "ci", header: "Check In", render: (r) => formatISTDateTime(r.check_in) },
    { key: "co", header: "Check Out", render: (r) => formatISTDateTime(r.check_out) },
    { key: "work", header: "Work / OT", render: (r) => <span className="tabular-nums">{Math.floor(r.work_minutes / 60)}h {r.work_minutes % 60}m {r.overtime_minutes > 0 ? `(+${r.overtime_minutes}m OT)` : ""}</span> },
    { key: "src", header: "Source", render: (r) => <Badge tone="neutral">{r.source}</Badge> },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Badge tone={statusTone(r.status)}>{r.status}</Badge>
          {r.is_late && <Badge tone="warning">Late</Badge>}
        </div>
      ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Attendance Management</h1>
            <p className="text-xs text-slate-500">Web, mobile & GPS check-in/out, break tracking, overtime, and correction approvals.</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select value={source} onChange={(e) => setSource(e.target.value)} aria-label="Check-in source">
              <option value="WEB">Web Portal</option>
              <option value="MOBILE">Mobile App</option>
              <option value="GPS">GPS Geo-Fence</option>
              <option value="BIOMETRIC">Biometric Sync</option>
            </Select>
            <Button onClick={handleCheckIn}><MapPin className="h-4 w-4" /> Check In</Button>
            <Button variant="outline" onClick={handleBreak}><Coffee className="h-4 w-4" /> Toggle Break</Button>
            <Button variant="secondary" onClick={handleCheckOut}><Clock className="h-4 w-4" /> Check Out</Button>
            <Button variant="outline" onClick={() => setCorrOpen(true)}><Plus className="h-4 w-4" /> Regularize</Button>
          </div>
        </div>

        <Card>
          <DataTable data={records} columns={columns} loading={loading} searchPlaceholder="Search attendance logs..." />
        </Card>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-sm font-semibold">Attendance Correction Requests</h2>
            <div className="space-y-2.5">
              {corrections.length === 0 ? (
                <p className="py-4 text-xs text-slate-400">No regularization requests pending.</p>
              ) : (
                corrections.map((c) => (
                  <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <div>
                      <div className="font-semibold">{c.employee_name} • {formatISTDate(c.date)}</div>
                      <div className="text-slate-500">{c.reason}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={statusTone(c.status)}>{c.status}</Badge>
                      {c.status === "PENDING" && hasPermission("attendance:approve") && (
                        <>
                          <Button size="sm" onClick={() => reviewCorrection(c.id, "APPROVED")}><Check className="h-3.5 w-3.5" /></Button>
                          <Button size="sm" variant="danger" onClick={() => reviewCorrection(c.id, "REJECTED")}><X className="h-3.5 w-3.5" /></Button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 text-sm font-semibold">Holiday Calendar (India)</h2>
            <div className="space-y-2">
              {holidays.map((h) => (
                <div key={h.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/60">
                  <span className="font-medium">{h.name}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-slate-500">{formatISTDate(h.date)}</span>
                    <Badge tone="info">{h.holiday_type}</Badge>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <Modal open={corrOpen} onClose={() => setCorrOpen(false)} title="Request Attendance Regularization">
        <form onSubmit={submitCorrection} className="space-y-3">
          <Input label="Date" type="date" required value={corrForm.date} onChange={(e) => setCorrForm({ ...corrForm, date: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Requested Check-In" type="datetime-local" required value={corrForm.requested_check_in} onChange={(e) => setCorrForm({ ...corrForm, requested_check_in: e.target.value })} />
            <Input label="Requested Check-Out" type="datetime-local" required value={corrForm.requested_check_out} onChange={(e) => setCorrForm({ ...corrForm, requested_check_out: e.target.value })} />
          </div>
          <Input label="Reason" required value={corrForm.reason} onChange={(e) => setCorrForm({ ...corrForm, reason: e.target.value })} placeholder="Forgot to punch / client site visit" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCorrOpen(false)}>Cancel</Button>
            <Button type="submit">Submit Request</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
