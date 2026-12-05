"use client";

import React, { useEffect, useState } from "react";
import { Download, Upload } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Column, DataTable, Input, Modal, Select } from "@/components/ui/primitives";
import { apiRequest, downloadFileWithAuth } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate } from "@/lib/formatters";

export default function DocumentsPage() {
  const { hasPermission, toast } = useAuth();
  const [docs, setDocs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("POLICY");
  const [expiryDate, setExpiryDate] = useState("");
  const [isPolicy, setIsPolicy] = useState(false);
  const [file, setFile] = useState<File | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      setDocs(await apiRequest<any[]>("/documents"));
    } catch (e: any) {
      toast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const upload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append("title", title);
    fd.append("category", category);
    if (expiryDate) fd.append("expiry_date", expiryDate);
    fd.append("is_company_policy", String(isPolicy));
    fd.append("file", file);
    try {
      await apiRequest("/documents/upload", { method: "POST", body: fd });
      toast("Document uploaded & versioned", "success");
      setOpen(false);
      setTitle("");
      setFile(null);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const cols: Column<any>[] = [
    { key: "title", header: "Document", render: (r) => <div><div className="font-medium">{r.title}</div><div className="text-xs text-slate-400">{r.file_name}</div></div> },
    { key: "cat", header: "Category", render: (r) => <Badge tone={r.is_company_policy ? "info" : "neutral"}>{r.category}</Badge> },
    { key: "ver", header: "Version", render: (r) => <span className="font-mono text-xs">v{r.version}</span> },
    {
      key: "exp",
      header: "Expiry",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <span>{r.expiry_date ? formatISTDate(r.expiry_date) : "—"}</span>
          {r.expiring_soon && <Badge tone="warning">Expiring Soon</Badge>}
        </div>
      ),
    },
    {
      key: "dl",
      header: "",
      render: (r) => (
        <Button size="sm" variant="outline" onClick={() => downloadFileWithAuth(`/documents/${r.id}/download`, r.file_name)}>
          <Download className="h-3.5 w-3.5" /> Download
        </Button>
      ),
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Document Management</h1>
            <p className="text-xs text-slate-500">Offer letters, company policies, KYC certificates, versioning, and expiry alerts.</p>
          </div>
          {hasPermission("documents:write") && (
            <Button onClick={() => setOpen(true)}><Upload className="h-4 w-4" /> Upload Document</Button>
          )}
        </div>
        <Card>
          <DataTable data={docs} columns={cols} loading={loading} searchPlaceholder="Search documents..." />
        </Card>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Upload Document">
        <form onSubmit={upload} className="space-y-3">
          <Input label="Document Title" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Employee Handbook 2026" />
          <div className="grid grid-cols-2 gap-3">
            <Select label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="POLICY">Company Policy</option>
              <option value="OFFER_LETTER">Offer / Appointment Letter</option>
              <option value="ID_PROOF">ID / KYC Document</option>
              <option value="EXPERIENCE">Experience / Relieving</option>
              <option value="EDUCATION">Education Certificate</option>
            </Select>
            <Input label="Expiry Date (Optional)" type="date" value={expiryDate} onChange={(e) => setExpiryDate(e.target.value)} />
          </div>
          <label className="flex items-center gap-2 text-xs font-medium">
            <input type="checkbox" checked={isPolicy} onChange={(e) => setIsPolicy(e.target.checked)} />
            Publish as Organization-wide Company Policy
          </label>
          <input type="file" required onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-xs" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Upload</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
