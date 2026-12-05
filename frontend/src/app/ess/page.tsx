"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, KeyRound, Laptop, Shield, User } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { apiRequest, downloadFileWithAuth } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR } from "@/lib/formatters";

export default function EssPortalPage() {
  const { user, employee, toast, refreshProfile } = useAuth();
  const [payslips, setPayslips] = useState<any[]>([]);
  const [balances, setBalances] = useState<any[]>([]);
  const [assets, setAssets] = useState<any[]>([]);
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [taxRegime, setTaxRegime] = useState("NEW");
  const [mfaSetup, setMfaSetup] = useState<any>(null);
  const [mfaCode, setMfaCode] = useState("");

  useEffect(() => {
    Promise.all([
      apiRequest<any[]>("/payroll/payslips").catch(() => []),
      apiRequest<any[]>("/leaves/balances").catch(() => []),
      apiRequest<any[]>("/assets").catch(() => []),
    ]).then(([ps, lb, ast]) => {
      setPayslips(ps);
      setBalances(lb);
      setAssets(ast);
    });
    if (employee?.id) {
      apiRequest<any>(`/employees/${employee.id}?reveal_sensitive=true`)
        .then((d) => {
          setPhone(d.phone || "");
          setAddress(d.current_address || "");
          setTaxRegime(d.tax_regime || "NEW");
        })
        .catch(() => {});
    }
  }, [employee?.id]);

  const saveSelf = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/employees/me/self?phone=${encodeURIComponent(phone)}&current_address=${encodeURIComponent(address)}&tax_regime=${taxRegime}`, {
        method: "PATCH",
      });
      toast("Self-service profile updated", "success");
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const startMfa = async () => {
    const res = await apiRequest("/auth/mfa/setup", { method: "POST" });
    setMfaSetup(res);
  };

  const confirmMfa = async () => {
    try {
      await apiRequest("/auth/mfa/enable", { method: "POST", body: JSON.stringify({ code: mfaCode }) });
      toast("MFA enabled on your account", "success");
      setMfaSetup(null);
      refreshProfile();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Employee & Manager Self-Service Portal</h1>
            <p className="text-xs text-slate-500">Manage personal profile, tax regime, payslips, leave balances, allocated assets, and account security.</p>
          </div>
          <div className="flex gap-2">
            <Link href="/leave"><Button variant="outline" size="sm">Apply Leave</Button></Link>
            <Link href="/expenses"><Button variant="outline" size="sm">Submit Expense</Button></Link>
            <Link href="/helpdesk"><Button size="sm">Raise HR Query</Button></Link>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <div className="mb-4 flex items-center gap-2">
              <User className="h-4 w-4 text-indigo-600" />
              <h2 className="text-sm font-semibold">My Profile & Tax Preferences</h2>
            </div>
            <form onSubmit={saveSelf} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input label="Full Name" disabled value={user?.full_name || ""} />
                <Input label="Employee Code" disabled value={employee?.employee_code || "N/A"} />
                <Input label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
                <Select label="Income Tax Regime (TDS)" value={taxRegime} onChange={(e) => setTaxRegime(e.target.value)}>
                  <option value="NEW">New Tax Regime (Default FY 2025-27)</option>
                  <option value="OLD">Old Tax Regime (80C/HRA)</option>
                </Select>
              </div>
              <Input label="Current Residential Address" value={address} onChange={(e) => setAddress(e.target.value)} />
              <div className="flex justify-end">
                <Button type="submit">Save Preferences</Button>
              </div>
            </form>
          </Card>

          <Card>
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-indigo-600" />
                <h2 className="text-sm font-semibold">Account Security & MFA</h2>
              </div>
              <Badge tone={user?.mfa_enabled ? "success" : "warning"}>{user?.mfa_enabled ? "MFA ON" : "MFA OFF"}</Badge>
            </div>
            <p className="text-xs text-slate-500">Protect your payroll and PII access with TOTP Multi-Factor Authentication.</p>
            {!user?.mfa_enabled && !mfaSetup && (
              <Button className="mt-4 w-full" variant="outline" onClick={startMfa}>
                <KeyRound className="h-4 w-4" /> Setup Authenticator App
              </Button>
            )}
            {mfaSetup && (
              <div className="mt-3 space-y-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800">
                <div className="font-mono break-all">Secret: {mfaSetup.secret}</div>
                <Input placeholder="Enter 6-digit code" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} />
                <Button size="sm" onClick={confirmMfa}>Verify & Enable</Button>
              </div>
            )}
          </Card>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-sm font-semibold">My Recent Payslips</h2>
            <div className="space-y-2">
              {payslips.length === 0 ? (
                <p className="py-4 text-xs text-slate-400">No payslips generated yet.</p>
              ) : (
                payslips.slice(0, 6).map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                    <div>
                      <div className="font-semibold">{p.month}/{p.year} • {p.payslip_number}</div>
                      <div className="text-slate-500">Net Pay: <span className="font-semibold text-emerald-600">{formatINR(p.net_pay)}</span></div>
                    </div>
                    <Button size="sm" variant="outline" onClick={() => downloadFileWithAuth(`/payroll/payslips/${p.id}/pdf`, `${p.payslip_number}.pdf`)}>
                      <Download className="h-3.5 w-3.5" /> PDF
                    </Button>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Laptop className="h-4 w-4 text-indigo-600" /> Assigned IT Assets & Leave Balances
            </h2>
            <div className="space-y-2">
              {assets.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/60">
                  <span>{a.name} ({a.asset_tag})</span>
                  <Badge tone="info">{a.condition}</Badge>
                </div>
              ))}
              {balances.map((b) => (
                <div key={b.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                  <span>{b.leave_type_name}</span>
                  <span className="font-semibold tabular-nums">{b.available} days left</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
