"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowUpRight,
  Briefcase,
  Cake,
  Clock,
  CreditCard,
  FileWarning,
  Megaphone,
  Sparkles,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  AnimatedNumber,
  Badge,
  Button,
  Card,
  Skeleton,
  StaggerGrid,
  StaggerItem,
  StatCard,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR, formatISTDate } from "@/lib/formatters";

export default function DashboardPage() {
  const { user, toast } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [clocking, setClocking] = useState(false);

  const load = () => {
    setLoading(true);
    apiRequest("/analytics/dashboard")
      .then(setData)
      .catch((e) => toast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const quickCheckIn = async () => {
    setClocking(true);
    try {
      await apiRequest("/attendance/check-in", { method: "POST", body: JSON.stringify({ source: "WEB" }) });
      toast("Checked in successfully (IST)", "success");
      load();
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setClocking(false);
    }
  };

  const todayIST = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "long",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date());

  const maxFunnel = Math.max(
    1,
    ...(data?.recruitment_pipeline?.map((p: any) => Number(p.count || 0)) || [1])
  );

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Executive Hero Banner */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
          className="relative overflow-hidden rounded-3xl border border-indigo-500/20 bg-gradient-to-br from-slate-950 via-indigo-950 to-sky-950 p-6 text-white shadow-xl shadow-indigo-950/15 sm:p-7"
        >
          {/* Decorative glow orbs */}
          <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-indigo-500/25 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-20 left-1/3 h-56 w-56 rounded-full bg-sky-400/20 blur-3xl" />

          <div className="relative z-10 flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-medium text-indigo-100 backdrop-blur-md">
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                {user?.roles.join(" • ")} • {todayIST} (IST)
              </div>
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
                Welcome back, {user?.full_name}
              </h1>
              <p className="max-w-xl text-xs leading-relaxed text-indigo-100/80">
                Real-time visibility across workforce operations, geo-verified attendance, hiring pipelines, and Indian statutory payroll.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                variant="secondary"
                onClick={quickCheckIn}
                disabled={clocking}
                className="bg-white text-slate-950 hover:bg-indigo-50 shadow-lg shadow-black/20"
              >
                <Clock className="h-4 w-4 text-indigo-600" />
                {clocking ? "Recording..." : "Quick Check-In"}
              </Button>
              <Link href="/ess">
                <Button
                  variant="outline"
                  className="border-white/25 bg-white/10 text-white backdrop-blur-md hover:border-white/40 hover:bg-white/20"
                >
                  <Sparkles className="h-4 w-4 text-sky-300" /> My ESS Portal
                </Button>
              </Link>
            </div>
          </div>
        </motion.div>

        {/* KPI Grid */}
        {loading || !data ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-32 w-full rounded-2xl" />
            ))}
          </div>
        ) : (
          <>
            <StaggerGrid className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Active Workforce"
                value={<AnimatedNumber value={Number(data.kpis.total_employees)} />}
                subtext={`${data.kpis.exited_employees} exited records archived`}
                icon={<Users className="h-4 w-4" />}
                accent="indigo"
                badge={<Badge tone="success">100% Synced</Badge>}
              />

              <StatCard
                label="Pending Approvals"
                value={<AnimatedNumber value={Number(data.kpis.pending_approvals)} />}
                subtext={`${data.pending_leave_count} leave • ${data.pending_expense_count} expense claims`}
                icon={<FileWarning className="h-4 w-4" />}
                accent="amber"
                badge={<Badge tone={data.kpis.pending_approvals > 0 ? "warning" : "success"}>{data.kpis.pending_approvals > 0 ? "Action" : "Clear"}</Badge>}
              />

              <StatCard
                label="Open Requisitions"
                value={<AnimatedNumber value={Number(data.kpis.open_positions)} />}
                subtext="Active hiring pipeline in ATS"
                icon={<Briefcase className="h-4 w-4" />}
                accent="sky"
                badge={<Badge tone="info">Hiring</Badge>}
              />

              <StatCard
                label="Latest Net Payroll"
                value={<AnimatedNumber value={Number(data.kpis.latest_payroll_net)} formatter={(n) => formatINR(n)} />}
                subtext={`${data.kpis.open_tickets} open HR helpdesk ticket(s)`}
                icon={<CreditCard className="h-4 w-4" />}
                accent="emerald"
              />
            </StaggerGrid>

            {/* Charts Row */}
            <StaggerGrid className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <StaggerItem>
                <Card className="h-full">
                  <div className="mb-4 flex items-center justify-between">
                    <div>
                      <h2 className="text-sm font-semibold">7-Day Attendance Overview</h2>
                      <p className="text-xs text-slate-500">Present vs late check-ins across organization</p>
                    </div>
                    <Badge tone="success">Live IST</Badge>
                  </div>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={data.attendance_trend}>
                        <defs>
                          <linearGradient id="attPresentGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.35} />
                            <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.02} />
                          </linearGradient>
                          <linearGradient id="attLateGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                            <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.02} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" strokeOpacity={0.6} />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                        <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: "12px",
                            border: "1px solid #e2e8f0",
                            boxShadow: "0 10px 25px rgba(15,23,42,0.08)",
                            fontSize: "12px",
                          }}
                        />
                        <Area type="monotone" dataKey="present" stroke="#4f46e5" strokeWidth={2.5} fill="url(#attPresentGrad)" name="Present" />
                        <Area type="monotone" dataKey="late" stroke="#f59e0b" strokeWidth={2} fill="url(#attLateGrad)" name="Late" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
              </StaggerItem>

              <StaggerItem>
                <Card className="h-full">
                  <div className="mb-4 flex items-center justify-between">
                    <div>
                      <h2 className="text-sm font-semibold">Department Headcount</h2>
                      <p className="text-xs text-slate-500">Active employee distribution by department</p>
                    </div>
                    <Link href="/employees" className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700">
                      Directory <ArrowUpRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.department_distribution}>
                        <defs>
                          <linearGradient id="deptBarGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#0ea5e9" />
                            <stop offset="100%" stopColor="#4f46e5" />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" strokeOpacity={0.6} />
                        <XAxis dataKey="department" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                        <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: "12px",
                            border: "1px solid #e2e8f0",
                            boxShadow: "0 10px 25px rgba(15,23,42,0.08)",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="count" fill="url(#deptBarGrad)" radius={[8, 8, 2, 2]} name="Employees" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
              </StaggerItem>
            </StaggerGrid>

            {/* Bottom Operational Cards */}
            <StaggerGrid className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <StaggerItem>
                <Card className="h-full">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-sm font-semibold">Recruitment Pipeline</h2>
                    <Link href="/recruitment" className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline">
                      Open ATS <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="space-y-3">
                    {data.recruitment_pipeline.map((item: any, idx: number) => {
                      const pct = Math.max(8, Math.round((Number(item.count || 0) / maxFunnel) * 100));
                      return (
                        <div key={item.stage} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-medium text-slate-600 dark:text-slate-300">{item.stage.replace("_", " ")}</span>
                            <span className="font-mono font-semibold text-slate-900 dark:text-white">{item.count}</span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                            <motion.div
                              initial={{ scaleX: 0 }}
                              animate={{ scaleX: 1 }}
                              transition={{ duration: 0.55, delay: 0.08 * idx, ease: [0.16, 1, 0.3, 1] }}
                              style={{ width: `${item.count > 0 ? pct : 4}%`, transformOrigin: "left" }}
                              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-sky-400"
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </Card>
              </StaggerItem>

              <StaggerItem>
                <Card className="h-full">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="flex items-center gap-2 text-sm font-semibold">
                      <Cake className="h-4 w-4 text-pink-500" /> Birthdays This Month
                    </h2>
                    <Link href="/calendar" className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline">
                      Calendar <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                  {data.upcoming_birthdays.length === 0 ? (
                    <p className="py-8 text-center text-xs text-slate-400">No upcoming birthdays this month.</p>
                  ) : (
                    <div className="space-y-2.5">
                      {data.upcoming_birthdays.map((b: any, i: number) => (
                        <motion.div
                          key={i}
                          whileHover={{ x: 3 }}
                          className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/80 px-3.5 py-2.5 text-xs transition-colors hover:border-pink-200 dark:border-slate-800 dark:bg-slate-800/50"
                        >
                          <div className="flex items-center gap-2.5">
                            <div className="flex h-7 w-7 items-center justify-center rounded-full bg-pink-100 text-[11px] font-bold text-pink-700 dark:bg-pink-950 dark:text-pink-300">
                              {b.name.slice(0, 2).toUpperCase()}
                            </div>
                            <span className="font-medium">{b.name}</span>
                          </div>
                          <Badge tone="success">{b.date}</Badge>
                        </motion.div>
                      ))}
                    </div>
                  )}
                </Card>
              </StaggerItem>

              <StaggerItem>
                <Card className="h-full">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="flex items-center gap-2 text-sm font-semibold">
                      <Megaphone className="h-4 w-4 text-indigo-500" /> Recent Announcements
                    </h2>
                    <Link href="/announcements" className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline">
                      View All <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="space-y-2.5">
                    {data.recent_announcements.map((a: any) => (
                      <motion.div
                        key={a.id}
                        whileHover={{ x: 3 }}
                        className="rounded-xl border border-slate-100 bg-slate-50/50 p-3 text-xs transition-colors hover:border-indigo-200 dark:border-slate-800 dark:bg-slate-800/40"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold line-clamp-1">{a.title}</span>
                          <Badge tone="info">{a.category}</Badge>
                        </div>
                        <div className="mt-1 text-[11px] text-slate-400">{formatISTDate(a.created_at)}</div>
                      </motion.div>
                    ))}
                  </div>
                </Card>
              </StaggerItem>
            </StaggerGrid>
          </>
        )}
      </div>
    </AppShell>
  );
}
