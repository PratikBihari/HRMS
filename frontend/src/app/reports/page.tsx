"use client";

import React, { useEffect, useState } from "react";
import { Download, Printer } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card } from "@/components/ui/primitives";
import { apiRequest, downloadFileWithAuth } from "@/lib/api-client";
import { formatINR } from "@/lib/formatters";

export default function ReportsPage() {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiRequest("/analytics/dashboard").then(setData).catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Reports & Analytics</h1>
            <p className="text-xs text-slate-500">Workforce, attendance, payroll & hiring analytics with CSV, Excel, and print exports.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => downloadFileWithAuth("/reports/export/headcount?fmt=xlsx", "headcount_report.xlsx")}>
              <Download className="h-4 w-4" /> Headcount Excel
            </Button>
            <Button variant="outline" size="sm" onClick={() => downloadFileWithAuth("/reports/export/payroll?fmt=xlsx", "payroll_report.xlsx")}>
              <Download className="h-4 w-4" /> Payroll Excel
            </Button>
            <Button variant="outline" size="sm" onClick={() => downloadFileWithAuth("/reports/export/attendance?fmt=csv", "attendance_report.csv")}>
              <Download className="h-4 w-4" /> Attendance CSV
            </Button>
            <Button size="sm" onClick={() => window.print()}>
              <Printer className="h-4 w-4" /> Print / PDF
            </Button>
          </div>
        </div>

        {data && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-4 text-sm font-semibold">Payroll Disbursement Trend (INR)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.payroll_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: any) => formatINR(val)} />
                    <Bar dataKey="gross" fill="#6366f1" radius={[6, 6, 0, 0]} name="Gross" />
                    <Bar dataKey="net" fill="#10b981" radius={[6, 6, 0, 0]} name="Net" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <h2 className="mb-4 text-sm font-semibold">Department Headcount Distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.department_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0ea5e9" radius={[6, 6, 0, 0]} name="Active Staff" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
