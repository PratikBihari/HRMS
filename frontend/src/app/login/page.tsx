"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { motion } from "framer-motion";
import { Building2, KeyRound, Lock, ShieldCheck, Sparkles, TrendingUp, Users } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { apiRequest, setStoredTokens } from "@/lib/api-client";
import { Button, Input, Modal } from "@/components/ui/primitives";

const loginSchema = z.object({
  email: z.string().email("Enter a valid work email"),
  password: z.string().min(6, "Password must be at least 6 characters"),
  tenantSlug: z.string().optional(),
  mfaCode: z.string().optional(),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { login, refreshProfile, toast } = useAuth();
  const [mfaStep, setMfaStep] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [regOpen, setRegOpen] = useState(false);
  const [forgotOpen, setForgotOpen] = useState(false);
  const [regForm, setRegForm] = useState({
    organization_name: "",
    tenant_slug: "",
    admin_name: "",
    admin_email: "",
    password: "",
    city: "Bengaluru",
    state: "Karnataka",
  });
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotResult, setForgotResult] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "admin@ydm.in", password: "YdmHrms@2026!", tenantSlug: "ydm-tech" },
  });

  const onSubmit = async (vals: LoginValues) => {
    setSubmitting(true);
    try {
      const res = await login(vals.email, vals.password, vals.tenantSlug, vals.mfaCode);
      if (res.mfaRequired) {
        setMfaStep(true);
        toast("Enter 6-digit MFA code from your authenticator app", "info");
      } else {
        toast("Signed in to YDM HRMS", "success");
        router.push("/dashboard");
      }
    } catch (err: any) {
      toast(err.message || "Authentication failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegisterOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const data = await apiRequest<any>("/auth/register-organization", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify(regForm),
      });
      setStoredTokens(data.access_token, data.refresh_token);
      await refreshProfile();
      toast(`Workspace '${data.tenant.name}' created!`, "success");
      setRegOpen(false);
      router.push("/dashboard");
    } catch (err: any) {
      toast(err.message || "Registration failed", "error");
    }
  };

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest<any>("/auth/forgot-password", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ email: forgotEmail }),
      });
      setForgotResult(res.reset_token_preview ? `Reset Token (dev preview): ${res.reset_token_preview}` : res.message);
      toast("Password reset instructions sent", "success");
    } catch (err: any) {
      toast(err.message, "error");
    }
  };

  const quickFill = (email: string) => {
    setValue("email", email);
    setValue("password", "YdmHrms@2026!");
    setValue("tenantSlug", "ydm-tech");
  };

  return (
    <div className="flex min-h-screen flex-col lg:flex-row bg-slate-50 dark:bg-[#070b14]">
      {/* Left Hero Panel */}
      <div className="relative overflow-hidden flex flex-col justify-between bg-gradient-to-br from-slate-950 via-indigo-950 to-slate-900 p-8 text-white lg:w-1/2 lg:p-14">
        <div className="pointer-events-none absolute -left-20 top-1/4 h-72 w-72 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -right-16 bottom-10 h-64 w-64 rounded-full bg-sky-500/20 blur-3xl" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-400 font-bold text-white shadow-lg shadow-indigo-500/30 ring-1 ring-white/20">
            Y
          </div>
          <div>
            <div className="text-base font-bold tracking-tight">YDM HRMS</div>
            <div className="text-xs text-indigo-200/80">Your Digital Manager • Enterprise SaaS</div>
          </div>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
          className="relative z-10 my-10 max-w-lg space-y-6"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200 backdrop-blur-md">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> India Payroll, RBAC & DPDP Act 2023 Ready
          </div>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl leading-tight">
            Modern people operations built for Indian enterprises.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Manage multi-tenant organizations, employee lifecycle, geo-verified attendance, multi-level leave approvals,
            configurable Indian payroll (PF, ESI, PT, TDS, Gratuity), ATS recruitment, and OKRs in one unified platform.
          </p>

          {/* Preview Glass Cards */}
          <div className="grid grid-cols-2 gap-3 pt-2">
            <motion.div
              whileHover={{ y: -2 }}
              className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur-md"
            >
              <div className="flex items-center justify-between text-xs text-indigo-200">
                <span>Monthly Payroll</span>
                <TrendingUp className="h-3.5 w-3.5 text-emerald-400" />
              </div>
              <div className="mt-2 text-lg font-bold tabular-nums">INR ₹ Engine</div>
              <div className="mt-0.5 text-[11px] text-slate-400">EPF • ESI • PT • TDS • PDF</div>
            </motion.div>
            <motion.div
              whileHover={{ y: -2 }}
              className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur-md"
            >
              <div className="flex items-center justify-between text-xs text-sky-200">
                <span>Access Governance</span>
                <Users className="h-3.5 w-3.5 text-sky-400" />
              </div>
              <div className="mt-2 text-lg font-bold">10 RBAC Roles</div>
              <div className="mt-0.5 text-[11px] text-slate-400">AES-256 PII + Argon2id</div>
            </motion.div>
          </div>
        </motion.div>

        <div className="relative z-10 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
          <span>© {new Date().getFullYear()} YDM – Your Digital Manager</span>
          <Link href="/careers/ydm-tech" className="inline-flex items-center gap-1 text-indigo-300 hover:text-white hover:underline">
            <Sparkles className="h-3.5 w-3.5" /> Explore Public Careers Portal →
          </Link>
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="bg-enterprise-canvas flex flex-1 items-center justify-center p-6 sm:p-10">
        <motion.div
          initial={{ opacity: 0, y: 14, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
          className="w-full max-w-md space-y-6 rounded-3xl border border-slate-200/90 bg-white/95 p-8 shadow-2xl shadow-slate-200/60 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/95 dark:shadow-none"
        >
          <div>
            <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white">Sign in to your workspace</h2>
            <p className="mt-1 text-xs text-slate-500">Enter your credentials or select a demo persona below.</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Input
              label="Organization Slug (Optional)"
              placeholder="ydm-tech"
              {...register("tenantSlug")}
              error={errors.tenantSlug?.message}
            />
            <Input
              label="Work Email"
              type="email"
              placeholder="admin@ydm.in"
              {...register("email")}
              error={errors.email?.message}
            />
            <Input
              label="Password"
              type="password"
              placeholder="••••••••"
              {...register("password")}
              error={errors.password?.message}
            />
            {mfaStep && (
              <Input
                label="Authenticator MFA Code"
                placeholder="6-digit code"
                {...register("mfaCode")}
              />
            )}

            <div className="flex items-center justify-between text-xs">
              <button type="button" onClick={() => setForgotOpen(true)} className="font-medium text-indigo-600 hover:underline">
                Forgot password?
              </button>
              <button type="button" onClick={() => setRegOpen(true)} className="font-medium text-slate-600 hover:text-indigo-600 dark:text-slate-300">
                Register Organization
              </button>
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={submitting}>
              <Lock className="h-4 w-4" />
              {submitting ? "Authenticating..." : "Sign In"}
            </Button>
          </form>

          {/* Demo Role Switcher */}
          <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Quick Demo Personas (Pass: YdmHrms@2026!)
            </p>
            <div className="flex flex-wrap gap-1.5">
              {[
                ["Org Admin", "admin@ydm.in"],
                ["HR Admin", "hr@ydm.in"],
                ["Payroll", "payroll@ydm.in"],
                ["Manager", "manager@ydm.in"],
                ["Employee", "employee@ydm.in"],
                ["Recruiter", "recruiter@ydm.in"],
                ["Auditor", "auditor@ydm.in"],
              ].map(([label, email]) => (
                <button
                  key={email}
                  type="button"
                  onClick={() => quickFill(email)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 transition-all hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </motion.div>
      </div>

      {/* Register Organization Modal */}
      <Modal open={regOpen} onClose={() => setRegOpen(false)} title="Register New Organization" subtitle="Create an isolated multi-tenant YDM HRMS workspace">
        <form onSubmit={handleRegisterOrg} className="space-y-3">
          <Input label="Company Name" required value={regForm.organization_name} onChange={(e) => setRegForm({ ...regForm, organization_name: e.target.value })} placeholder="Acme India Pvt Ltd" />
          <Input label="Workspace Slug (lowercase)" required value={regForm.tenant_slug} onChange={(e) => setRegForm({ ...regForm, tenant_slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "") })} placeholder="acme-india" />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Admin Full Name" required value={regForm.admin_name} onChange={(e) => setRegForm({ ...regForm, admin_name: e.target.value })} />
            <Input label="Admin Email" type="email" required value={regForm.admin_email} onChange={(e) => setRegForm({ ...regForm, admin_email: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Input label="City" required value={regForm.city} onChange={(e) => setRegForm({ ...regForm, city: e.target.value })} />
            <Input label="State" required value={regForm.state} onChange={(e) => setRegForm({ ...regForm, state: e.target.value })} />
          </div>
          <Input label="Password (min 8 chars)" type="password" required minLength={8} value={regForm.password} onChange={(e) => setRegForm({ ...regForm, password: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setRegOpen(false)}>Cancel</Button>
            <Button type="submit">
              <Building2 className="h-4 w-4" /> Create Workspace
            </Button>
          </div>
        </form>
      </Modal>

      {/* Forgot Password Modal */}
      <Modal open={forgotOpen} onClose={() => setForgotOpen(false)} title="Reset Password" subtitle="We will send a secure single-use reset link">
        <form onSubmit={handleForgotPassword} className="space-y-4">
          <Input label="Registered Email" type="email" required value={forgotEmail} onChange={(e) => setForgotEmail(e.target.value)} placeholder="you@company.in" />
          {forgotResult && <p className="rounded-xl bg-indigo-50 p-3 text-xs font-mono text-indigo-800 break-all">{forgotResult}</p>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setForgotOpen(false)}>Close</Button>
            <Button type="submit"><KeyRound className="h-4 w-4" /> Send Reset Link</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
