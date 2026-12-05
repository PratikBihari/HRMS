"use client";

import React, { useEffect, useState } from "react";
import { CalendarDays } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Card, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { formatISTDate } from "@/lib/formatters";

export default function CalendarPage() {
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [year, setYear] = useState(new Date().getFullYear());
  const [events, setEvents] = useState<any[]>([]);

  useEffect(() => {
    apiRequest<{ events: any[] }>(`/calendar?month=${month}&year=${year}`)
      .then((d) => setEvents(d.events || []))
      .catch(() => {});
  }, [month, year]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">HR Calendar</h1>
            <p className="text-xs text-slate-500">Holidays, birthdays, work anniversaries, leaves, interviews, trainings, and payroll dates.</p>
          </div>
          <div className="flex items-center gap-2">
            <Select value={month} onChange={(e) => setMonth(Number(e.target.value))}>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>{new Date(2026, m - 1, 1).toLocaleString("en-IN", { month: "long" })}</option>
              ))}
            </Select>
            <Select value={year} onChange={(e) => setYear(Number(e.target.value))}>
              {[2025, 2026, 2027].map((y) => <option key={y} value={y}>{y}</option>)}
            </Select>
          </div>
        </div>

        <Card>
          <div className="space-y-2.5">
            {events.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-400">No events scheduled for this month.</p>
            ) : (
              events.map((ev, i) => (
                <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 px-4 py-3 text-xs dark:border-slate-800">
                  <div className="flex items-center gap-3">
                    <CalendarDays className="h-4 w-4 text-indigo-600" />
                    <div>
                      <div className="font-semibold text-sm">{ev.title}</div>
                      <div className="text-slate-500">{formatISTDate(ev.date)}</div>
                    </div>
                  </div>
                  <Badge tone={ev.type === "HOLIDAY" ? "success" : ev.type === "PAYROLL" ? "warning" : "info"}>{ev.type}</Badge>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
