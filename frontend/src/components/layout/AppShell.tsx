"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  Award,
  BarChart3,
  Bell,
  Briefcase,
  Building2,
  CalendarDays,
  ChevronDown,
  Clock,
  Command,
  CreditCard,
  FileText,
  GraduationCap,
  HelpCircle,
  Laptop,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Receipt,
  Search,
  Settings,
  Sparkles,
  Sun,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { apiRequest } from "@/lib/api-client";
import { cn } from "@/lib/formatters";
import { Badge, Modal } from "@/components/ui/primitives";

const NAV_GROUPS = [
  {
    group: "Core",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, perm: null },
      { href: "/employees", label: "Employee Management", icon: Users, perm: "employees:read" },
      { href: "/recruitment", label: "Recruitment", icon: Briefcase, perm: "recruitment:read" },
    ],
  },
  {
    group: "Time & Pay",
    items: [
      { href: "/attendance", label: "Attendance", icon: Clock, perm: "attendance:read" },
      { href: "/leave", label: "Leave Management", icon: CalendarDays, perm: "leave:read" },
      { href: "/shifts", label: "Shift Management", icon: UserCheck, perm: "shifts:read" },
      { href: "/payroll", label: "Payroll", icon: CreditCard, perm: "payroll:read" },
    ],
  },
  {
    group: "Talent & Ops",
    items: [
      { href: "/performance", label: "Performance", icon: Award, perm: "performance:read" },
      { href: "/expenses", label: "Expense Management", icon: Receipt, perm: "expenses:read" },
      { href: "/assets", label: "Assets", icon: Laptop, perm: "assets:read" },
      { href: "/documents", label: "Documents", icon: FileText, perm: "documents:read" },
      { href: "/training", label: "Training", icon: GraduationCap, perm: "training:read" },
    ],
  },
  {
    group: "Workspace",
    items: [
      { href: "/reports", label: "Reports & Analytics", icon: BarChart3, perm: "reports:read" },
      { href: "/announcements", label: "Announcements", icon: Megaphone, perm: "announcements:read" },
      { href: "/helpdesk", label: "HR Helpdesk", icon: LifeBuoy, perm: "helpdesk:read" },
      { href: "/calendar", label: "HR Calendar", icon: CalendarDays, perm: null },
      { href: "/settings", label: "Settings", icon: Settings, perm: null },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, tenant, loading, darkMode, toggleDarkMode, hasPermission, logout, unreadNotifications, refreshNotificationsCount } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [tenants, setTenants] = useState<any[]>([]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (user) {
      apiRequest<any[]>("/organization/tenants")
        .then(setTenants)
        .catch(() => {});
    }
  }, [user]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const visibleGroups = useMemo(
    () =>
      NAV_GROUPS.map((g) => ({
        group: g.group,
        items: g.items.filter((item) => !item.perm || hasPermission(item.perm)),
      })).filter((g) => g.items.length > 0),
    [hasPermission]
  );

  const flatVisibleItems = useMemo(() => visibleGroups.flatMap((g) => g.items), [visibleGroups]);

  const cmdMatches = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return flatVisibleItems;
    return flatVisibleItems.filter((i) => i.label.toLowerCase().includes(q));
  }, [flatVisibleItems, searchTerm]);

  const openNotifications = async () => {
    const next = !notifOpen;
    setNotifOpen(next);
    setQuickOpen(false);
    if (next) {
      try {
        const res = await apiRequest<{ items: any[] }>("/notifications");
        setNotifs(res.items || []);
      } catch {
        // ignore
      }
    }
  };

  const markAllRead = async () => {
    await apiRequest("/notifications/read-all", { method: "POST" });
    await refreshNotificationsCount();
    setNotifs((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-[#070b14]">
        <motion.div
          initial={{ opacity: 0, scale: 0.94 }}
          animate={{ opacity: 1, scale: 1 }}
          className="flex flex-col items-center gap-3"
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-sky-500 font-bold text-white shadow-lg shadow-indigo-500/30 animate-pulse">
            Y
          </div>
          <p className="text-xs font-medium tracking-wide text-slate-500">Loading YDM HRMS Workspace...</p>
        </motion.div>
      </div>
    );
  }

  const sidebarContent = (isCompact: boolean) => (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center border-b border-slate-200/80 dark:border-slate-800/80", isCompact ? "justify-center px-2" : "justify-between px-4")}>
        <Link href="/dashboard" className="flex items-center gap-3 min-w-0">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-sky-500 font-bold text-white shadow-md shadow-indigo-500/25 ring-1 ring-white/20">
            Y
          </div>
          {!isCompact && (
            <div className="min-w-0">
              <div className="truncate text-sm font-bold tracking-tight text-slate-900 dark:text-white">YDM HRMS</div>
              <div className="truncate text-[11px] font-medium text-slate-500 dark:text-slate-400">Your Digital Manager</div>
            </div>
          )}
        </Link>
        {!isCompact && (
          <button
            onClick={() => setCollapsed(true)}
            aria-label="Collapse sidebar"
            className="hidden lg:flex rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>

      {isCompact && (
        <div className="hidden lg:flex justify-center py-2 border-b border-slate-100 dark:border-slate-800/70">
          <button
            onClick={() => setCollapsed(false)}
            aria-label="Expand sidebar"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        </div>
      )}

      <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4" aria-label="Primary sidebar">
        {visibleGroups.map((grp) => (
          <div key={grp.group} className="space-y-1">
            {!isCompact && (
              <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-slate-400 dark:text-slate-500">
                {grp.group}
              </div>
            )}
            {grp.items.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  title={isCompact ? item.label : undefined}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    "relative group flex items-center gap-3 rounded-xl px-3 py-2 text-[13px] font-medium transition-colors",
                    isCompact && "justify-center px-2",
                    active
                      ? "text-indigo-700 dark:text-indigo-300"
                      : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100"
                  )}
                >
                  {active && (
                    <motion.span
                      layoutId="active-nav-pill"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-50 to-sky-50/70 ring-1 ring-indigo-200/70 dark:from-indigo-950/90 dark:to-sky-950/40 dark:ring-indigo-800/60"
                    />
                  )}
                  <Icon
                    className={cn(
                      "relative z-10 h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-110",
                      active ? "text-indigo-600 dark:text-indigo-400" : "text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-300"
                    )}
                  />
                  {!isCompact && <span className="relative z-10 truncate">{item.label}</span>}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="border-t border-slate-200/80 p-3 dark:border-slate-800">
        <Link
          href="/ess"
          className={cn(
            "flex items-center rounded-xl bg-gradient-to-r from-slate-100 to-slate-50 px-3 py-2.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200/80 transition-all hover:ring-indigo-300 dark:from-slate-800/90 dark:to-slate-900 dark:text-slate-200 dark:ring-slate-700/80",
            isCompact ? "justify-center px-2" : "justify-between"
          )}
        >
          {isCompact ? (
            <Sparkles className="h-4 w-4 text-indigo-500" />
          ) : (
            <>
              <span className="flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-indigo-500" /> ESS / Manager
              </span>
              <Badge tone="info">{user.data_scope}</Badge>
            </>
          )}
        </Link>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-[#070b14] dark:text-slate-100">
      {/* Desktop Sidebar */}
      <motion.aside
        animate={{ width: collapsed ? 76 : 256 }}
        transition={{ type: "spring", stiffness: 320, damping: 32 }}
        className="hidden shrink-0 border-r border-slate-200/80 bg-white/95 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-900/95 lg:block"
      >
        <div className="sticky top-0 h-screen">{sidebarContent(collapsed)}</div>
      </motion.aside>

      {/* Mobile Navigation Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 340, damping: 34 }}
              className="fixed inset-y-0 left-0 w-72 bg-white shadow-2xl dark:bg-slate-900"
            >
              <button
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="absolute right-3 top-4 z-20 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
              {sidebarContent(false)}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content Area */}
      <div className="bg-enterprise-canvas flex min-w-0 flex-1 flex-col overflow-x-hidden">
        {/* Top Navigation */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-2 border-b border-slate-200/75 bg-white/80 px-4 backdrop-blur-xl dark:border-slate-800/80 dark:bg-slate-900/80 lg:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-2.5">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="shrink-0 rounded-xl p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="hidden sm:flex h-9 w-full max-w-[210px] lg:max-w-[290px] items-center justify-between gap-2 rounded-xl border border-slate-200/90 bg-slate-50/90 px-3 text-xs text-slate-500 transition-all hover:border-indigo-300 hover:bg-white dark:border-slate-700/80 dark:bg-slate-950/70 dark:text-slate-400"
            >
              <span className="flex min-w-0 items-center gap-2 truncate">
                <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                <span className="truncate">Jump to module...</span>
              </span>
              <kbd className="inline-flex shrink-0 items-center gap-0.5 rounded-md border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-500 dark:border-slate-700 dark:bg-slate-900">
                <Command className="h-2.5 w-2.5" />K
              </kbd>
            </button>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {/* Organization Switcher */}
            <div className="hidden xl:flex items-center gap-1.5 rounded-xl border border-slate-200/90 bg-slate-50/90 px-3 py-1.5 text-xs font-medium dark:border-slate-700/80 dark:bg-slate-800/70">
              <Building2 className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
              <span className="max-w-[140px] truncate">{tenant?.name || "YDM Workspace"}</span>
              {tenants.length > 1 && <Badge tone="info">{tenants.length}</Badge>}
            </div>

            {/* Quick Actions */}
            <div className="relative">
              <button
                onClick={() => {
                  setQuickOpen(!quickOpen);
                  setNotifOpen(false);
                }}
                className="flex h-9 shrink-0 whitespace-nowrap items-center gap-1.5 rounded-xl bg-gradient-to-b from-indigo-500 to-indigo-600 px-3 text-xs font-medium text-white shadow-sm shadow-indigo-500/25 ring-1 ring-inset ring-white/15 transition-all hover:from-indigo-600 hover:to-indigo-700 active:scale-[0.98]"
              >
                <Plus className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Quick Action</span>
                <ChevronDown className={cn("h-3 w-3 transition-transform duration-150", quickOpen && "rotate-180")} />
              </button>
              <AnimatePresence>
                {quickOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.96 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 4, scale: 0.96 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 mt-2 w-56 rounded-2xl border border-slate-200 bg-white/95 p-1.5 shadow-xl backdrop-blur-xl dark:border-slate-800 dark:bg-slate-900/95"
                  >
                    <Link href="/attendance" onClick={() => setQuickOpen(false)} className="block rounded-xl px-3 py-2 text-xs font-medium transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:hover:bg-slate-800">
                      Clock In / Attendance
                    </Link>
                    <Link href="/leave" onClick={() => setQuickOpen(false)} className="block rounded-xl px-3 py-2 text-xs font-medium transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:hover:bg-slate-800">
                      Apply for Leave
                    </Link>
                    {hasPermission("employees:write") && (
                      <Link href="/employees" onClick={() => setQuickOpen(false)} className="block rounded-xl px-3 py-2 text-xs font-medium transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:hover:bg-slate-800">
                        Add New Employee
                      </Link>
                    )}
                    {hasPermission("payroll:process") && (
                      <Link href="/payroll" onClick={() => setQuickOpen(false)} className="block rounded-xl px-3 py-2 text-xs font-medium transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:hover:bg-slate-800">
                        Run Monthly Payroll
                      </Link>
                    )}
                    <Link href="/helpdesk" onClick={() => setQuickOpen(false)} className="block rounded-xl px-3 py-2 text-xs font-medium transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:hover:bg-slate-800">
                      Raise HR Query
                    </Link>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Theme Toggle */}
            <button
              onClick={toggleDarkMode}
              aria-label="Toggle dark mode"
              className="rounded-xl p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={openNotifications}
                aria-label="Notifications"
                className="relative rounded-xl p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {unreadNotifications > 0 && (
                  <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white shadow-sm ring-2 ring-white dark:ring-slate-900">
                    {unreadNotifications}
                  </span>
                )}
              </button>
              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.96 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 4, scale: 0.96 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 mt-2 w-80 rounded-2xl border border-slate-200 bg-white/95 p-3 shadow-xl backdrop-blur-xl dark:border-slate-800 dark:bg-slate-900/95"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-xs font-semibold">Notifications</span>
                      <button onClick={markAllRead} className="text-[11px] font-medium text-indigo-600 hover:underline">
                        Mark all read
                      </button>
                    </div>
                    <div className="max-h-72 space-y-2 overflow-y-auto">
                      {notifs.length === 0 ? (
                        <p className="py-6 text-center text-xs text-slate-400">You&apos;re all caught up.</p>
                      ) : (
                        notifs.map((n) => (
                          <div
                            key={n.id}
                            className={cn(
                              "rounded-xl border p-2.5 text-xs transition-colors",
                              n.is_read ? "border-slate-100 dark:border-slate-800" : "border-indigo-200 bg-indigo-50/60 dark:border-indigo-900 dark:bg-indigo-950/40"
                            )}
                          >
                            <div className="font-semibold text-slate-800 dark:text-slate-100">{n.title}</div>
                            <div className="mt-0.5 text-slate-500 dark:text-slate-400">{n.message}</div>
                          </div>
                        ))
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Help Center */}
            <Link
              href="/helpdesk"
              aria-label="Help center"
              className="hidden sm:flex rounded-xl p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <HelpCircle className="h-4 w-4" />
            </Link>

            {/* User Profile + Logout */}
            <div className="flex items-center gap-2 border-l border-slate-200/80 pl-2 dark:border-slate-800">
              <Link href="/ess" className="flex items-center gap-2 rounded-xl px-2 py-1 transition-colors hover:bg-slate-100 dark:hover:bg-slate-800">
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-indigo-600 to-sky-500 text-xs font-bold text-white shadow-sm">
                  {user.full_name.slice(0, 2).toUpperCase()}
                </div>
                <div className="hidden text-left xl:block">
                  <div className="max-w-[120px] truncate text-xs font-semibold">{user.full_name}</div>
                  <div className="max-w-[120px] truncate text-[10px] text-slate-500">{user.roles[0] || "Employee"}</div>
                </div>
              </Link>
              <button
                onClick={logout}
                title="Sign out"
                aria-label="Sign out"
                className="rounded-xl p-2 text-slate-400 transition-colors hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <motion.div
            key={pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
          >
            {children}
          </motion.div>
        </main>
      </div>

      {/* Command Palette Modal (Cmd/Ctrl+K) */}
      <Modal open={cmdOpen} onClose={() => setCmdOpen(false)} title="Quick Navigation" subtitle="Jump instantly to any YDM HRMS module" maxWidth="max-w-lg">
        <div className="space-y-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              autoFocus
              type="search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && cmdMatches.length > 0) {
                  router.push(cmdMatches[0].href);
                  setCmdOpen(false);
                  setSearchTerm("");
                }
              }}
              placeholder="Type a module name (e.g. Payroll, Attendance, Employees)..."
              className="h-10 w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="max-h-72 space-y-1 overflow-y-auto">
            {cmdMatches.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.href}
                  type="button"
                  onClick={() => {
                    router.push(item.href);
                    setCmdOpen(false);
                    setSearchTerm("");
                  }}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm font-medium text-slate-700 transition-colors hover:bg-indigo-50 hover:text-indigo-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <span className="flex items-center gap-3">
                    <Icon className="h-4 w-4 text-indigo-500" />
                    {item.label}
                  </span>
                  <span className="font-mono text-[11px] text-slate-400">{item.href}</span>
                </button>
              );
            })}
            {cmdMatches.length === 0 && <p className="py-6 text-center text-xs text-slate-400">No matching modules found.</p>}
          </div>
        </div>
      </Modal>
    </div>
  );
}
