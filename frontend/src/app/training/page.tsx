"use client";

import React, { useEffect, useState } from "react";
import { Award, GraduationCap, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatISTDate } from "@/lib/formatters";

export default function TrainingPage() {
  const { hasPermission, toast } = useAuth();
  const [programs, setPrograms] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    category: "TECHNICAL",
    trainer_name: "",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date().toISOString().slice(0, 10),
    duration_hours: "6",
    description: "",
  });

  const load = async () => {
    try {
      setPrograms(await apiRequest<any[]>("/training/programs"));
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createProgram = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/training/programs", {
      method: "POST",
      body: JSON.stringify({ ...form, duration_hours: Number(form.duration_hours) }),
    });
    toast("Training program created", "success");
    setOpen(false);
    load();
  };

  const enroll = async (id: string) => {
    await apiRequest(`/training/programs/${id}/enroll`, { method: "POST" });
    toast("Enrolled in training program", "success");
    load();
  };

  const complete = async (enrId: string) => {
    await apiRequest(`/training/enrollments/${enrId}`, {
      method: "PATCH",
      body: JSON.stringify({ completion_percent: 100, assessment_score: 92 }),
    });
    toast("Training marked completed — certificate issued!", "success");
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Training & Development</h1>
            <p className="text-xs text-slate-500">Upskilling programs, enrollments, completion progress, and certifications.</p>
          </div>
          {hasPermission("training:write") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Create Program</Button>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {programs.map((p) => (
            <Card key={p.id}>
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2">
                  <GraduationCap className="h-5 w-5 text-indigo-600" />
                  <div>
                    <h3 className="text-sm font-semibold">{p.title}</h3>
                    <p className="text-xs text-slate-500">{p.category} • Trainer: {p.trainer_name || "Internal"}</p>
                  </div>
                </div>
                <Badge tone={statusTone(p.status)}>{p.status}</Badge>
              </div>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{p.description}</p>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
                <span className="text-slate-500">{formatISTDate(p.start_date)} • {p.duration_hours} hrs • {p.enrolled_count} enrolled</span>
                {!p.my_enrollment ? (
                  <Button size="sm" onClick={() => enroll(p.id)}>Enroll</Button>
                ) : p.my_enrollment.status !== "COMPLETED" ? (
                  <Button size="sm" variant="outline" onClick={() => complete(p.my_enrollment.id)}>
                    Mark Complete ({p.my_enrollment.completion_percent}%)
                  </Button>
                ) : (
                  <Badge tone="success"><Award className="mr-1 h-3 w-3" /> {p.my_enrollment.certificate_code}</Badge>
                )}
              </div>
            </Card>
          ))}
        </div>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="New Training Program">
        <form onSubmit={createProgram} className="space-y-3">
          <Input label="Title" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Select label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="TECHNICAL">Technical</option>
              <option value="COMPLIANCE">Compliance</option>
              <option value="LEADERSHIP">Leadership</option>
            </Select>
            <Input label="Trainer" value={form.trainer_name} onChange={(e) => setForm({ ...form, trainer_name: e.target.value })} />
            <Input label="Start Date" type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            <Input label="End Date" type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
          </div>
          <Input label="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Program</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
