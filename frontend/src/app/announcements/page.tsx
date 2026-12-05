"use client";

import React, { useEffect, useState } from "react";
import { Check, Megaphone, Pin, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDateTime } from "@/lib/formatters";

export default function AnnouncementsPage() {
  const { hasPermission, toast } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", content: "", category: "COMPANY", is_pinned: false });

  const load = async () => {
    setItems(await apiRequest<any[]>("/announcements"));
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/announcements", { method: "POST", body: JSON.stringify(form) });
    toast("Announcement published", "success");
    setOpen(false);
    load();
  };

  const markRead = async (id: string) => {
    await apiRequest(`/announcements/${id}/read`, { method: "POST" });
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Announcements & Communications</h1>
            <p className="text-xs text-slate-500">Company updates, policy notices, events, and read tracking.</p>
          </div>
          {hasPermission("announcements:write") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Publish Announcement</Button>
          )}
        </div>

        <div className="space-y-4">
          {items.map((a) => (
            <Card key={a.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Megaphone className="h-4 w-4 text-indigo-600" />
                    <h3 className="text-base font-semibold">{a.title}</h3>
                    {a.is_pinned && <Badge tone="warning"><Pin className="mr-1 h-3 w-3" /> Pinned</Badge>}
                    <Badge tone="info">{a.category}</Badge>
                  </div>
                  <p className="text-sm text-slate-600 dark:text-slate-300">{a.content}</p>
                  <p className="text-[11px] text-slate-400">Published {formatISTDateTime(a.created_at)}</p>
                </div>
                {!a.is_read ? (
                  <Button size="sm" variant="outline" onClick={() => markRead(a.id)}>
                    <Check className="h-3.5 w-3.5" /> Acknowledge
                  </Button>
                ) : (
                  <Badge tone="success">Read</Badge>
                )}
              </div>
            </Card>
          ))}
        </div>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Publish Announcement">
        <form onSubmit={create} className="space-y-3">
          <Input label="Headline" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <Select label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
            <option value="COMPANY">Company-wide</option>
            <option value="POLICY">Policy Update</option>
            <option value="EVENT">Event</option>
            <option value="DEPARTMENT">Department</option>
          </Select>
          <Input label="Message" required value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          <label className="flex items-center gap-2 text-xs font-medium">
            <input type="checkbox" checked={form.is_pinned} onChange={(e) => setForm({ ...form, is_pinned: e.target.checked })} />
            Pin to top
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Publish</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
