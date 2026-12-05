"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Briefcase, MapPin, Send } from "lucide-react";
import { API_BASE } from "@/lib/api-client";
import { formatINR } from "@/lib/formatters";
import { Badge, Button, Card, Input, Modal } from "@/components/ui/primitives";

export default function PublicCareersPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug || "ydm-tech";
  const [company, setCompany] = useState("");
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedJob, setSelectedJob] = useState<any>(null);
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", total_experience_years: "3" });
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [submitted, setSubmitted] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/recruitment/careers/${slug}`)
      .then((r) => r.json())
      .then((d) => {
        setCompany(d.company_name || slug);
        setJobs(d.jobs || []);
      })
      .finally(() => setLoading(false));
  }, [slug]);

  const handleApply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedJob) return;
    const fd = new FormData();
    fd.append("job_id", selectedJob.id);
    fd.append("full_name", form.full_name);
    fd.append("email", form.email);
    fd.append("phone", form.phone);
    fd.append("total_experience_years", form.total_experience_years);
    if (resumeFile) fd.append("resume", resumeFile);

    const res = await fetch(`${API_BASE}/recruitment/careers/${slug}/apply`, { method: "POST", body: fd });
    if (res.ok) {
      setSubmitted(`Application received for ${selectedJob.title}! Our talent team will reach out shortly.`);
      setSelectedJob(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#090d16]">
      <header className="border-b border-slate-200 bg-white px-6 py-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 font-bold text-white">Y</div>
            <div>
              <h1 className="text-base font-bold">{company} Careers</h1>
              <p className="text-xs text-slate-500">Powered by YDM HRMS</p>
            </div>
          </div>
          <Link href="/login">
            <Button variant="outline" size="sm">Employee Sign In</Button>
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 p-6">
        {submitted && (
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
            {submitted}
          </div>
        )}

        <div>
          <h2 className="text-2xl font-bold tracking-tight">Open Positions</h2>
          <p className="mt-1 text-sm text-slate-500">Join our growing teams across Bengaluru, Mumbai, and Gurugram.</p>
        </div>

        {loading ? (
          <p className="text-sm text-slate-500">Loading open roles...</p>
        ) : (
          <div className="grid gap-4">
            {jobs.map((job) => (
              <Card key={job.id} className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-semibold">{job.title}</h3>
                    <Badge tone="info">{job.job_code}</Badge>
                    <Badge tone="success">{job.openings} Opening(s)</Badge>
                  </div>
                  <p className="text-xs text-slate-500">{job.description}</p>
                  <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-slate-600 dark:text-slate-300">
                    <span className="inline-flex items-center gap-1"><Briefcase className="h-3.5 w-3.5" /> {job.experience_range}</span>
                    <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> India • {job.employment_type}</span>
                    {job.salary_min_inr && (
                      <span>{formatINR(job.salary_min_inr)} – {formatINR(job.salary_max_inr)} / yr</span>
                    )}
                  </div>
                </div>
                <Button onClick={() => setSelectedJob(job)}>Apply Now</Button>
              </Card>
            ))}
          </div>
        )}
      </main>

      <Modal open={!!selectedJob} onClose={() => setSelectedJob(null)} title={`Apply: ${selectedJob?.title || ""}`}>
        <form onSubmit={handleApply} className="space-y-3">
          <Input label="Full Name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <Input label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            <Input label="Experience (Years)" type="number" step="0.5" value={form.total_experience_years} onChange={(e) => setForm({ ...form, total_experience_years: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">Resume (PDF/DOCX)</label>
            <input type="file" accept=".pdf,.doc,.docx" onChange={(e) => setResumeFile(e.target.files?.[0] || null)} className="text-xs" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setSelectedJob(null)}>Cancel</Button>
            <Button type="submit"><Send className="h-4 w-4" /> Submit Application</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
