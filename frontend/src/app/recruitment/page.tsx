"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Calendar, ExternalLink, Plus, UserPlus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatINR, formatISTDateTime } from "@/lib/formatters";

const STAGES = ["APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "SELECTED", "OFFER_RELEASED", "HIRED", "REJECTED"];

export default function RecruitmentPage() {
  const { tenant, hasPermission, toast } = useAuth();
  const [jobs, setJobs] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [interviews, setInterviews] = useState<any[]>([]);
  const [jobOpen, setJobOpen] = useState(false);
  const [candOpen, setCandOpen] = useState(false);
  const [ivOpen, setIvOpen] = useState<any>(null);
  const [jobForm, setJobForm] = useState({ title: "", job_code: "REQ-2026-03", experience_range: "2-5 Years", salary_min_inr: "1200000", salary_max_inr: "1800000", openings: "1", description: "" });
  const [candForm, setCandForm] = useState({ job_id: "", full_name: "", email: "", phone: "", current_company: "", total_experience_years: "3" });
  const [ivForm, setIvForm] = useState({ round_name: "Technical Round 1", scheduled_at: new Date().toISOString().slice(0, 16), meeting_link: "https://meet.ydm.in/interview" });

  const load = async () => {
    try {
      const [j, c, iv] = await Promise.all([
        apiRequest<any[]>("/recruitment/jobs"),
        apiRequest<any[]>("/recruitment/candidates"),
        apiRequest<any[]>("/recruitment/interviews"),
      ]);
      setJobs(j);
      setCandidates(c);
      setInterviews(iv);
      if (j.length > 0 && !candForm.job_id) setCandForm((f) => ({ ...f, job_id: j[0].id }));
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createJob = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/recruitment/jobs", {
      method: "POST",
      body: JSON.stringify({
        ...jobForm,
        openings: Number(jobForm.openings),
        salary_min_inr: Number(jobForm.salary_min_inr),
        salary_max_inr: Number(jobForm.salary_max_inr),
      }),
    });
    toast("Job requisition published", "success");
    setJobOpen(false);
    load();
  };

  const createCand = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/recruitment/candidates", {
      method: "POST",
      body: JSON.stringify({ ...candForm, total_experience_years: Number(candForm.total_experience_years) }),
    });
    toast("Candidate added to ATS", "success");
    setCandOpen(false);
    load();
  };

  const moveStage = async (id: string, stage: string) => {
    await apiRequest(`/recruitment/candidates/${id}/stage`, { method: "PATCH", body: JSON.stringify({ stage }) });
    toast(`Candidate moved to ${stage}`, "success");
    load();
  };

  const scheduleIv = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ivOpen) return;
    await apiRequest("/recruitment/interviews", {
      method: "POST",
      body: JSON.stringify({
        candidate_id: ivOpen.id,
        round_name: ivForm.round_name,
        scheduled_at: new Date(ivForm.scheduled_at).toISOString(),
        meeting_link: ivForm.meeting_link,
      }),
    });
    toast("Interview scheduled", "success");
    setIvOpen(null);
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Recruitment & Applicant Tracking (ATS)</h1>
            <p className="text-xs text-slate-500">Requisitions, career portal, candidate pipeline, interviews, and offers.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href={`/careers/${tenant?.slug || "ydm-tech"}`} target="_blank">
              <Button variant="outline" size="sm"><ExternalLink className="h-4 w-4" /> Public Career Page</Button>
            </Link>
            {hasPermission("recruitment:write") && (
              <>
                <Button variant="outline" size="sm" onClick={() => setCandOpen(true)}><UserPlus className="h-4 w-4" /> Add Candidate</Button>
                <Button size="sm" onClick={() => setJobOpen(true)}><Plus className="h-4 w-4" /> New Job</Button>
              </>
            )}
          </div>
        </div>

        {/* Open Jobs */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {jobs.map((j) => (
            <Card key={j.id}>
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-sm font-semibold">{j.title}</h3>
                  <p className="text-xs text-slate-500">{j.job_code} • {j.department_name} • {j.experience_range}</p>
                </div>
                <Badge tone={statusTone(j.status)}>{j.status}</Badge>
              </div>
              <p className="mt-2 line-clamp-2 text-xs text-slate-600 dark:text-slate-300">{j.description}</p>
              <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
                <span>{j.salary_min_inr ? `${formatINR(j.salary_min_inr)} – ${formatINR(j.salary_max_inr)}` : "Competitive"}</span>
                <Badge tone="info">{j.applicant_count} Applicant(s)</Badge>
              </div>
            </Card>
          ))}
        </div>

        {/* Candidate Pipeline */}
        <Card>
          <h2 className="mb-4 text-sm font-semibold">Candidate Pipeline</h2>
          <div className="space-y-3">
            {candidates.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 p-3.5 text-xs dark:border-slate-800">
                <div>
                  <div className="font-semibold text-sm">{c.full_name}</div>
                  <div className="text-slate-500">{c.job_title} • {c.current_company || c.source} • {c.total_experience_years} yrs</div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={statusTone(c.stage)}>{c.stage}</Badge>
                  {hasPermission("recruitment:write") && (
                    <>
                      <Select value={c.stage} onChange={(e) => moveStage(c.id, e.target.value)} aria-label="Change stage">
                        {STAGES.map((st) => <option key={st} value={st}>{st}</option>)}
                      </Select>
                      <Button size="sm" variant="outline" onClick={() => setIvOpen(c)}>
                        <Calendar className="h-3.5 w-3.5" /> Interview
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Scheduled Interviews */}
        <Card>
          <h2 className="mb-3 text-sm font-semibold">Scheduled Interviews</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {interviews.map((iv) => (
              <div key={iv.id} className="rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{iv.candidate_name}</span>
                  <Badge tone={statusTone(iv.status)}>{iv.status}</Badge>
                </div>
                <div className="mt-1 text-slate-500">{iv.round_name} • {formatISTDateTime(iv.scheduled_at)}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Modal open={jobOpen} onClose={() => setJobOpen(false)} title="Create Job Opening">
        <form onSubmit={createJob} className="space-y-3">
          <Input label="Job Title" required value={jobForm.title} onChange={(e) => setJobForm({ ...jobForm, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Job Code" required value={jobForm.job_code} onChange={(e) => setJobForm({ ...jobForm, job_code: e.target.value })} />
            <Input label="Experience" value={jobForm.experience_range} onChange={(e) => setJobForm({ ...jobForm, experience_range: e.target.value })} />
            <Input label="Min CTC (INR)" type="number" value={jobForm.salary_min_inr} onChange={(e) => setJobForm({ ...jobForm, salary_min_inr: e.target.value })} />
            <Input label="Max CTC (INR)" type="number" value={jobForm.salary_max_inr} onChange={(e) => setJobForm({ ...jobForm, salary_max_inr: e.target.value })} />
          </div>
          <Input label="Description" required value={jobForm.description} onChange={(e) => setJobForm({ ...jobForm, description: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setJobOpen(false)}>Cancel</Button>
            <Button type="submit">Publish Job</Button>
          </div>
        </form>
      </Modal>

      <Modal open={candOpen} onClose={() => setCandOpen(false)} title="Add Candidate">
        <form onSubmit={createCand} className="space-y-3">
          <Select label="Job" value={candForm.job_id} onChange={(e) => setCandForm({ ...candForm, job_id: e.target.value })}>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </Select>
          <Input label="Full Name" required value={candForm.full_name} onChange={(e) => setCandForm({ ...candForm, full_name: e.target.value })} />
          <Input label="Email" type="email" required value={candForm.email} onChange={(e) => setCandForm({ ...candForm, email: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Current Company" value={candForm.current_company} onChange={(e) => setCandForm({ ...candForm, current_company: e.target.value })} />
            <Input label="Experience (Yrs)" type="number" step="0.5" value={candForm.total_experience_years} onChange={(e) => setCandForm({ ...candForm, total_experience_years: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCandOpen(false)}>Cancel</Button>
            <Button type="submit">Add Candidate</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!ivOpen} onClose={() => setIvOpen(null)} title={`Schedule Interview: ${ivOpen?.full_name || ""}`}>
        <form onSubmit={scheduleIv} className="space-y-3">
          <Input label="Round Name" required value={ivForm.round_name} onChange={(e) => setIvForm({ ...ivForm, round_name: e.target.value })} />
          <Input label="Date & Time" type="datetime-local" required value={ivForm.scheduled_at} onChange={(e) => setIvForm({ ...ivForm, scheduled_at: e.target.value })} />
          <Input label="Meeting Link" value={ivForm.meeting_link} onChange={(e) => setIvForm({ ...ivForm, meeting_link: e.target.value })} />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setIvOpen(null)}>Cancel</Button>
            <Button type="submit">Schedule</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
