"use client";

import { useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

type Task = {
  id: string;
  title: string;
  status: string;
  priority: string;
  due_date: string | null;
  dependents: { id: string; title: string }[];
};

export function TasksBoard({ projectId }: { projectId: string }) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token) {
      Promise.resolve().then(() => setError("Sign in to view the delivery plan."));
      return;
    }
    void apiRequest<Task[]>(`/projects/${projectId}/tasks`, token)
      .then(setTasks)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load tasks."));
  }, [projectId]);

  return (
    <section>
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Delivery</p>
      <h1 className="mt-3 text-3xl font-semibold">Tasks &amp; Plan</h1>
      {error && <p className="mt-5 text-rose-700">{error}</p>}
      <div className="mt-6 space-y-3">
        {tasks.map((task) => (
          <article className="rounded-2xl border border-slate-200 bg-white p-5" key={task.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-semibold">{task.title}</h2>
                <p className="mt-1 text-sm capitalize text-slate-500">{task.status} · {task.priority}</p>
              </div>
              <p className="text-sm text-slate-500">Due {task.due_date ?? "not scheduled"}</p>
            </div>
            {task.dependents.length > 0 && (
              <p className="mt-4 text-sm text-amber-800">
                Blocks: {task.dependents.map((dependent) => dependent.title).join(", ")}
              </p>
            )}
          </article>
        ))}
        {tasks.length === 0 && !error && <p className="text-slate-600">No planned tasks yet.</p>}
      </div>
    </section>
  );
}
