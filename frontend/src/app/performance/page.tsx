"use client";

import React, { useEffect, useState } from "react";
import { Award, Plus, Target } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, Modal, Select, statusTone } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

export default function PerformancePage() {
  const { toast } = useAuth();
  const [cycles, setCycles] = useState<any[]>([]);
  const [goals, setGoals] = useState<any[]>([]);
  const [reviews, setReviews] = useState<any[]>([]);
  const [goalOpen, setGoalOpen] = useState(false);
  const [goalForm, setGoalForm] = useState({ title: "", goal_type: "OKR", weightage: "30", target_value: "100%" });

  const load = async () => {
    try {
      const [c, g, r] = await Promise.all([
        apiRequest<any[]>("/performance/cycles"),
        apiRequest<any[]>("/performance/goals"),
        apiRequest<any[]>("/performance/reviews"),
      ]);
      setCycles(c);
      setGoals(g);
      setReviews(r);
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/performance/goals", {
        method: "POST",
        body: JSON.stringify({
          title: goalForm.title,
          goal_type: goalForm.goal_type,
          weightage: Number(goalForm.weightage),
          target_value: goalForm.target_value,
          cycle_id: cycles[0]?.id || null,
        }),
      });
      toast("OKR / KPI goal created", "success");
      setGoalOpen(false);
      load();
    } catch (e: any) {
      toast(e.message, "error");
    }
  };

  const bumpGoal = async (id: string, nextVal: number) => {
    await apiRequest(`/performance/goals/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ progress_percent: Math.min(100, nextVal) }),
    });
    toast("Goal progress updated", "success");
    load();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Performance, OKRs & Appraisals</h1>
            <p className="text-xs text-slate-500">Review cycles, KPIs/OKRs, self-assessment, 360-degree feedback, and promotions.</p>
          </div>
          <Button onClick={() => setGoalOpen(true)}><Plus className="h-4 w-4" /> Add Goal / OKR</Button>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><Target className="h-4 w-4 text-indigo-600" /> Goals & OKRs</h2>
            <div className="space-y-3">
              {goals.map((g) => (
                <div key={g.id} className="rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{g.title}</span>
                    <Badge tone={statusTone(g.status)}>{g.goal_type} • {g.progress_percent}%</Badge>
                  </div>
                  <div className="mt-1 text-slate-500">{g.employee_name} • Target: {g.target_value || "100%"}</div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div className="h-full bg-indigo-600 transition-all" style={{ width: `${g.progress_percent}%` }} />
                  </div>
                  <div className="mt-2 flex justify-end gap-2">
                    <Button size="sm" variant="outline" onClick={() => bumpGoal(g.id, g.progress_percent + 10)}>+10% Progress</Button>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><Award className="h-4 w-4 text-amber-500" /> Appraisal Reviews</h2>
            <div className="space-y-3">
              {reviews.map((r) => (
                <div key={r.id} className="rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{r.employee_name}</span>
                    <Badge tone={statusTone(r.status)}>{r.status}</Badge>
                  </div>
                  <div className="mt-1 text-slate-500">
                    Self Rating: {r.self_rating ?? "—"} / 5 • Manager Rating: {r.manager_rating ?? "Pending"}
                  </div>
                  {r.self_assessment && <p className="mt-2 italic text-slate-600 dark:text-slate-300">&ldquo;{r.self_assessment}&rdquo;</p>}
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <Modal open={goalOpen} onClose={() => setGoalOpen(false)} title="Create Performance Goal / OKR">
        <form onSubmit={createGoal} className="space-y-3">
          <Input label="Goal Title" required value={goalForm.title} onChange={(e) => setGoalForm({ ...goalForm, title: e.target.value })} />
          <div className="grid grid-cols-3 gap-3">
            <Select label="Type" value={goalForm.goal_type} onChange={(e) => setGoalForm({ ...goalForm, goal_type: e.target.value })}>
              <option value="OKR">OKR</option>
              <option value="KPI">KPI</option>
            </Select>
            <Input label="Weightage %" type="number" value={goalForm.weightage} onChange={(e) => setGoalForm({ ...goalForm, weightage: e.target.value })} />
            <Input label="Target" value={goalForm.target_value} onChange={(e) => setGoalForm({ ...goalForm, target_value: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setGoalOpen(false)}>Cancel</Button>
            <Button type="submit">Save Goal</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
