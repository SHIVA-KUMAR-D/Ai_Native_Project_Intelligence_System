"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

type Risk = {
  id: string;
  title: string;
  severity: string;
  rationale: string;
  status: string;
};

type Health = {
  project_id: string;
  health_score: number | null;
  fallback_notice: string | null;
  signals: {
    tasks_completed_pct: number | null;
    tests_passing_pct: number | null;
    vcs_activity_status: string;
    recent_commits_14d: number;
  };
  open_risks: Risk[];
  trend: { date: string; commits: number; test_runs: number }[];
};

type Task = { id: string; title: string; status: string };

export function HealthDashboard({ projectId }: { projectId: string }) {
  const [health, setHealth] = useState<Health | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [taskId, setTaskId] = useState("");
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const [resultMessage, setResultMessage] = useState("");

  const refresh = useCallback(async (authToken: string) => {
    const [healthData, taskData] = await Promise.all([
      apiRequest<Health>(`/projects/${projectId}/health`, authToken),
      apiRequest<Task[]>(`/projects/${projectId}/tasks`, authToken),
    ]);
    setHealth(healthData);
    setTasks(taskData);
    if (!taskId && taskData.length) setTaskId(taskData[0].id);
  }, [projectId, taskId]);

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => {
      setToken(authToken);
      if (authToken) {
        void refresh(authToken).catch((reason: unknown) =>
          setError(reason instanceof Error ? reason.message : "Could not load health."),
        );
      } else {
        setError("Sign in to view project health.");
      }
    });
  }, [refresh]);

  async function dismissRisk(riskId: string) {
    if (!token) return;
    try {
      await apiRequest(`/projects/${projectId}/risks/${riskId}`, token, {
        method: "PATCH",
        body: JSON.stringify({ status: "REJECT", rationale: "Dismissed by project reviewer." }),
      });
      await refresh(token);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not dismiss risk.");
    }
  }

  async function simulateCommit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !taskId) return;
    setBusy(true);
    setError("");
    setResultMessage("");
    try {
      await apiRequest(`/projects/${projectId}/simulate/commit`, token, {
        method: "POST",
        body: JSON.stringify({
          task_id: taskId,
          repo_name: "project-intelligence-demo",
          message: "Simulated implementation progress",
        }),
      });
      setResultMessage("Commit evidence recorded and health recalculated.");
      await refresh(token);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not simulate commit.");
    } finally {
      setBusy(false);
    }
  }

  async function simulateTest(status: "PASSED" | "FAILED") {
    if (!token || !taskId) return;
    setBusy(true);
    setError("");
    setResultMessage("");
    try {
      await apiRequest(`/projects/${projectId}/simulate/test-run`, token, {
        method: "POST",
        body: JSON.stringify({
          task_id: taskId,
          code: `DEMO-${Date.now()}`,
          title: "Live demo test execution",
          status,
        }),
      });
      setResultMessage(`${status} test evidence recorded and health recalculated.`);
      await refresh(token);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not simulate test.");
    } finally {
      setBusy(false);
    }
  }

  const maxActivity = Math.max(
    1,
    ...(health?.trend ?? []).map((day) => day.commits + day.test_runs),
  );

  return (
    <section className="space-y-8">
      <header>
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">
          Evidence dashboard
        </p>
        <h1 className="mt-3 text-3xl font-semibold text-slate-950">Project health</h1>
        <p className="mt-2 text-slate-600">
          Health score weights task completion (50%), test pass rate (30%), and
          recent version-control activity (20%).
        </p>
      </header>
      {error && <p className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      {resultMessage && <p className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{resultMessage}</p>}
      {!health ? (
        <p className="text-slate-600">Loading project evidence...</p>
      ) : (
        <>
          {health.fallback_notice && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              {health.fallback_notice}
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <SignalCard label="Overall health" value={health.health_score === null ? "No data" : `${health.health_score}%`} />
            <SignalCard label="Tasks completed" value={percent(health.signals.tasks_completed_pct)} />
            <SignalCard label="Tests passing" value={percent(health.signals.tests_passing_pct)} />
            <SignalCard label="VCS activity" value={`${health.signals.recent_commits_14d} commits · ${health.signals.vcs_activity_status}`} />
          </div>
          <section className="rounded-2xl border border-slate-200 bg-white p-6">
            <h2 className="text-lg font-semibold">Progress evidence · last 7 days</h2>
            <div className="mt-5 grid grid-cols-7 gap-3" role="img" aria-label="Daily commits and test runs over the last seven days">
              {health.trend.map((day) => {
                const total = day.commits + day.test_runs;
                const height = Math.max(8, Math.round((total / maxActivity) * 88));
                return (
                  <div className="flex flex-col items-center gap-2" key={day.date} title={`${day.commits} commits and ${day.test_runs} test runs`}>
                    <div className="flex h-24 w-full items-end justify-center gap-1 rounded-lg bg-slate-50 p-1">
                      <div className="w-3 rounded-t bg-cyan-700" style={{ height: `${day.commits ? height : 3}px` }} />
                      <div className="w-3 rounded-t bg-emerald-500" style={{ height: `${day.test_runs ? height : 3}px` }} />
                    </div>
                    <span className="text-[10px] text-slate-500">{day.date.slice(5)}</span>
                  </div>
                );
              })}
            </div>
            <p className="mt-3 text-xs text-slate-500">Blue: commits · Green: test runs</p>
          </section>
          <section>
            <h2 className="text-xl font-semibold">Active risks</h2>
            <div className="mt-4 grid gap-3">
              {health.open_risks.map((risk) => (
                <article className="rounded-2xl border border-amber-200 bg-amber-50 p-5" key={risk.id}>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-slate-950">{risk.title}</p>
                      <p className="mt-1 text-xs font-semibold uppercase text-amber-800">{risk.severity} · {risk.status}</p>
                    </div>
                    <button className="rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm font-medium" onClick={() => void dismissRisk(risk.id)} type="button">
                      Dismiss
                    </button>
                  </div>
                  <p className="mt-3 text-sm leading-6 text-slate-700">{risk.rationale}</p>
                </article>
              ))}
              {health.open_risks.length === 0 && <p className="text-sm text-slate-600">No active risks detected.</p>}
            </div>
          </section>
        </>
      )}
      <section className="rounded-2xl border border-slate-200 bg-white">
        <button aria-expanded={simulatorOpen} className="flex w-full items-center justify-between p-5 text-left font-semibold" onClick={() => setSimulatorOpen((value) => !value)} type="button">
          <span>Demo Evidence Simulator</span><span>{simulatorOpen ? "−" : "+"}</span>
        </button>
        {simulatorOpen && (
          <div className="border-t border-slate-100 p-5">
            <label className="block text-sm font-medium" htmlFor="sim-task">Linked task</label>
            <select className="mt-2 w-full rounded-lg border border-slate-300 p-3" id="sim-task" onChange={(event) => setTaskId(event.target.value)} value={taskId}>
              {tasks.map((task) => <option key={task.id} value={task.id}>{task.title} ({task.status})</option>)}
            </select>
            <form className="mt-4 flex flex-wrap gap-3" onSubmit={simulateCommit}>
              <button className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50" disabled={busy || !taskId} type="submit">Simulate commit</button>
              <button className="rounded-lg border border-emerald-300 px-4 py-2.5 text-sm font-semibold text-emerald-900 disabled:opacity-50" disabled={busy || !taskId} onClick={() => void simulateTest("PASSED")} type="button">Simulate passed test</button>
              <button className="rounded-lg border border-rose-300 px-4 py-2.5 text-sm font-semibold text-rose-900 disabled:opacity-50" disabled={busy || !taskId} onClick={() => void simulateTest("FAILED")} type="button">Simulate failed test</button>
            </form>
          </div>
        )}
      </section>
    </section>
  );
}

function percent(value: number | null) {
  return value === null ? "No data" : `${value.toFixed(1)}%`;
}

function SignalCard({ label, value }: { label: string; value: string }) {
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-3 text-xl font-semibold capitalize text-slate-950">{value}</p>
    </article>
  );
}
