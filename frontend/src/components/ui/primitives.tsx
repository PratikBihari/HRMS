"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { animate, motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Inbox, Search, X } from "lucide-react";
import { cn } from "@/lib/formatters";

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
}) {
  const styles = {
    primary:
      "bg-gradient-to-b from-indigo-500 to-indigo-600 text-white hover:from-indigo-600 hover:to-indigo-700 shadow-sm shadow-indigo-500/25 ring-1 ring-inset ring-white/15 disabled:opacity-50",
    secondary:
      "bg-slate-900 text-white hover:bg-slate-800 shadow-sm dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-white",
    outline:
      "border border-slate-200/90 bg-white text-slate-700 shadow-xs hover:border-slate-300 hover:bg-slate-50/90 dark:border-slate-700/90 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800",
    ghost:
      "text-slate-600 hover:bg-slate-100/90 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/80 dark:hover:text-white",
    danger: "bg-gradient-to-b from-rose-500 to-rose-600 text-white hover:from-rose-600 hover:to-rose-700 shadow-sm shadow-rose-500/20",
  };
  const sizes = {
    sm: "h-8 px-3 text-xs rounded-lg",
    md: "h-9 px-4 text-sm rounded-xl",
    lg: "h-11 px-5 text-sm rounded-xl",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 font-medium transition-all duration-150 hover:-translate-y-[0.5px] active:translate-y-0 active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none",
        styles[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({
  className,
  interactive = false,
  children,
}: {
  className?: string;
  interactive?: boolean;
  children: React.ReactNode;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
      whileHover={interactive ? { y: -2 } : undefined}
      className={cn(
        "rounded-2xl border border-slate-200/80 bg-white/95 p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04),0_6px_20px_rgba(15,23,42,0.02)] backdrop-blur-sm transition-colors hover:border-slate-300/80 dark:border-slate-800/90 dark:bg-slate-900/95 dark:hover:border-slate-700/80",
        className
      )}
    >
      {children}
    </motion.div>
  );
}

export function StaggerGrid({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: { transition: { staggerChildren: 0.05 } },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 10 },
        visible: { opacity: 1, y: 0, transition: { duration: 0.28, ease: [0.16, 1, 0.3, 1] } },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function AnimatedNumber({
  value,
  formatter,
}: {
  value: number;
  formatter?: (n: number) => string;
}) {
  const [display, setDisplay] = useState(value);
  useEffect(() => {
    const controls = animate(0, value, {
      duration: 0.7,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (latest) => setDisplay(latest),
    });
    return () => controls.stop();
  }, [value]);

  return <>{formatter ? formatter(display) : Math.round(display).toLocaleString("en-IN")}</>;
}

export function StatCard({
  label,
  value,
  subtext,
  icon,
  accent = "indigo",
  badge,
}: {
  label: string;
  value: React.ReactNode;
  subtext: string;
  icon: React.ReactNode;
  accent?: "indigo" | "amber" | "sky" | "emerald";
  badge?: React.ReactNode;
}) {
  const accents = {
    indigo: {
      bar: "from-indigo-500 to-violet-500",
      iconBg: "bg-indigo-50 text-indigo-600 ring-indigo-500/15 dark:bg-indigo-950/80 dark:text-indigo-400",
    },
    amber: {
      bar: "from-amber-400 to-orange-500",
      iconBg: "bg-amber-50 text-amber-600 ring-amber-500/15 dark:bg-amber-950/80 dark:text-amber-400",
    },
    sky: {
      bar: "from-sky-400 to-cyan-500",
      iconBg: "bg-sky-50 text-sky-600 ring-sky-500/15 dark:bg-sky-950/80 dark:text-sky-400",
    },
    emerald: {
      bar: "from-emerald-400 to-teal-500",
      iconBg: "bg-emerald-50 text-emerald-600 ring-emerald-500/15 dark:bg-emerald-950/80 dark:text-emerald-400",
    },
  }[accent];

  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 12 },
        visible: { opacity: 1, y: 0, transition: { duration: 0.3, ease: [0.16, 1, 0.3, 1] } },
      }}
      whileHover={{ y: -3 }}
      transition={{ type: "spring", stiffness: 360, damping: 26 }}
      className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04),0_8px_24px_rgba(15,23,42,0.03)] transition-colors hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
    >
      <div className={cn("absolute inset-x-0 top-0 h-1 bg-gradient-to-r opacity-85 transition-opacity group-hover:opacity-100", accents.bar)} />
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold tracking-wide text-slate-500 dark:text-slate-400">{label}</span>
        <div className={cn("rounded-xl p-2 ring-1 transition-transform duration-200 group-hover:scale-110", accents.iconBg)}>
          {icon}
        </div>
      </div>
      <div className="mt-3 flex items-baseline justify-between gap-2">
        <div className="text-2xl font-bold tracking-tight tabular-nums text-slate-900 dark:text-white">{value}</div>
        {badge}
      </div>
      <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">{subtext}</p>
    </motion.div>
  );
}

export function Badge({
  tone = "neutral",
  children,
  className,
}: {
  tone?: "neutral" | "success" | "warning" | "danger" | "info";
  children: React.ReactNode;
  className?: string;
}) {
  const tones = {
    neutral: "bg-slate-100/90 text-slate-700 border-slate-200/60 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    success: "bg-emerald-50 text-emerald-700 border-emerald-200/70 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/50",
    warning: "bg-amber-50 text-amber-700 border-amber-200/70 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/50",
    danger: "bg-rose-50 text-rose-700 border-rose-200/70 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/50",
    info: "bg-indigo-50 text-indigo-700 border-indigo-200/70 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800/50",
  };
  return (
    <span className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", tones[tone], className)}>
      {children}
    </span>
  );
}

export function statusTone(status: string): "neutral" | "success" | "warning" | "danger" | "info" {
  const s = (status || "").toUpperCase();
  if (["ACTIVE", "PRESENT", "APPROVED", "PAID", "COMPLETED", "HIRED", "RESOLVED", "CLOSED", "SETTLED", "AVAILABLE"].includes(s))
    return "success";
  if (["PENDING", "PREVIEW", "LEVEL1_APPROVED", "IN_PROGRESS", "ONBOARDING", "OPEN", "UPCOMING", "SCHEDULED", "SHORTLISTED"].includes(s))
    return "warning";
  if (["REJECTED", "ABSENT", "LOP", "TERMINATED", "EXITED", "CANCELLED", "LOCKED", "MAINTENANCE"].includes(s))
    return "danger";
  return "info";
}

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string }>(
  ({ label, error, className, ...props }, ref) => (
    <div className="space-y-1.5">
      {label && <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">{label}</label>}
      <input
        ref={ref}
        className={cn(
          "h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 transition-shadow focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100",
          error && "border-rose-500",
          className
        )}
        {...props}
      />
      {error && <p className="text-xs text-rose-500">{error}</p>}
    </div>
  )
);
Input.displayName = "Input";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string; error?: string }>(
  ({ label, error, className, children, ...props }, ref) => (
    <div className="space-y-1.5">
      {label && <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">{label}</label>}
      <select
        ref={ref}
        className={cn(
          "h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 transition-shadow focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100",
          className
        )}
        {...props}
      >
        {children}
      </select>
      {error && <p className="text-xs text-rose-500">{error}</p>}
    </div>
  )
);
Select.displayName = "Select";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-xl bg-slate-200/80 dark:bg-slate-800/80", className)} />;
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.98 }}
      animate={{ opacity: 1, scale: 1 }}
      className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 py-12 px-6 text-center dark:border-slate-800 dark:bg-slate-900/40"
    >
      <div className="mb-3 rounded-2xl bg-indigo-50 p-3.5 text-indigo-600 ring-1 ring-indigo-500/15 dark:bg-indigo-950 dark:text-indigo-400">
        <Inbox className="h-6 w-6" />
      </div>
      <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </motion.div>
  );
}

/** Native accessible <dialog> Modal following modern-web-guidance */
export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = "max-w-xl",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
      className={cn(
        "m-auto w-[calc(100%-2rem)] rounded-2xl border border-slate-200/90 bg-white p-0 text-slate-900 shadow-2xl dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100",
        maxWidth
      )}
    >
      <div className="flex items-start justify-between border-b border-slate-100 bg-slate-50/60 px-6 py-4 dark:border-slate-800 dark:bg-slate-900/60">
        <div>
          <h2 id={titleId} className="text-base font-semibold">
            {title}
          </h2>
          {subtitle && <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-200/70 hover:text-slate-700 dark:hover:bg-slate-800"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="max-h-[75vh] overflow-y-auto p-6">{children}</div>
    </dialog>
  );
}

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

export function DataTable<T>({
  data,
  columns,
  loading,
  searchable = true,
  searchPlaceholder = "Search records...",
  searchFilter,
  pageSize = 10,
  emptyTitle = "No records found",
  emptyDescription = "Try adjusting filters or creating a new record.",
  toolbarRight,
}: {
  data: T[];
  columns: Column<T>[];
  loading?: boolean;
  searchable?: boolean;
  searchPlaceholder?: string;
  searchFilter?: (row: T, q: string) => boolean;
  pageSize?: number;
  emptyTitle?: string;
  emptyDescription?: string;
  toolbarRight?: React.ReactNode;
}) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const filtered = React.useMemo(() => {
    if (!query.trim()) return data;
    const q = query.toLowerCase();
    if (searchFilter) return data.filter((r) => searchFilter(r, q));
    return data.filter((r) => JSON.stringify(r).toLowerCase().includes(q));
  }, [data, query, searchFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageItems = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  return (
    <div className="space-y-3">
      {(searchable || toolbarRight) && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {searchable ? (
            <div className="relative w-full sm:max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="search"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
                placeholder={searchPlaceholder}
                className="h-9 w-full rounded-xl border border-slate-200 bg-white pl-9 pr-3 text-sm transition-shadow focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          ) : (
            <div />
          )}
          {toolbarRight && <div className="flex flex-wrap items-center gap-2">{toolbarRight}</div>}
        </div>
      )}

      {loading ? (
        <div className="space-y-2">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      ) : pageItems.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <div className="table-wrapper max-h-[540px]" tabIndex={0} role="region" aria-label="Data table">
            <table className="text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/95 text-[11px] font-semibold uppercase tracking-wider text-slate-500 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95 dark:text-slate-400">
                  {columns.map((c) => (
                    <th key={c.key} className={cn("whitespace-nowrap px-4 py-3", c.className)}>
                      {c.header}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                {pageItems.map((row, idx) => (
                  <tr key={idx} className="transition-colors duration-100 hover:bg-indigo-50/35 dark:hover:bg-slate-800/50">
                    {columns.map((c) => (
                      <td key={c.key} className={cn("px-4 py-3 text-slate-700 dark:text-slate-200", c.className)}>
                        {c.render(row)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {totalPages > 1 && (
            <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/50 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900/50">
              <span>
                Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, filtered.length)} of {filtered.length}
              </span>
              <div className="flex items-center gap-1">
                <Button variant="ghost" size="sm" disabled={safePage <= 1} onClick={() => setPage((p) => p - 1)}>
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <span className="px-2 font-medium text-slate-700 dark:text-slate-300">
                  {safePage} / {totalPages}
                </span>
                <Button variant="ghost" size="sm" disabled={safePage >= totalPages} onClick={() => setPage((p) => p + 1)}>
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
