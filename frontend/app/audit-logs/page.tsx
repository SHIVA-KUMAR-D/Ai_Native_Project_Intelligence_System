"use client";

import { useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

type Project = { id: string; name: string };
type Audit = {
  id: string;
  actor_type: string;
  action: string;
  entity_type: string;
  approval_status: string;
  created_at: string;
};

export default function AuditLogsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [items, setItems] = useState<Audit[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token) {
      Promise.resolve().then(() => setError("Sign in with a PM or Admin account."));
      return;
    }
    void apiRequest<Project[]>("/projects", token)
      .then((rows) => {
        setProjects(rows);
        if (rows.length) setProjectId(rows[0].id);
      })
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load projects."),
      );
  }, []);

  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token || !projectId) return;
    void apiRequest<{ items: Audit[] }>(`/projects/${projectId}/audit-logs`, token)
      .then((result) => setItems(result.items))
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load audit history."),
      );
  }, [projectId]);

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-6 py-12">
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Governance</p>
      <h1 className="mt-3 text-3xl font-semibold">Audit logs</h1>
      <p className="mt-2 text-slate-600">AI proposals, blocked actions, and human decisions.</p>
      {projects.length > 0 && (
        <select aria-label="Project" className="mt-6 rounded-lg border border-slate-300 bg-white p-3" onChange={(event) => setProjectId(event.target.value)} value={projectId}>
          {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
        </select>
      )}
      {error && <p className="mt-5 text-rose-700">{error}</p>}
      <div className="mt-6 overflow-x-auto rounded-2xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-600"><tr><th className="p-4">Action</th><th className="p-4">Actor</th><th className="p-4">Entity</th><th className="p-4">Approval</th><th className="p-4">Time</th></tr></thead>
          <tbody>
            {items.map((item) => (
              <tr className="border-t border-slate-100" key={item.id}>
                <td className="p-4 font-medium">{item.action}</td>
                <td className="p-4 capitalize">{item.actor_type.replaceAll("_", " ")}</td>
                <td className="p-4">{item.entity_type}</td>
                <td className="p-4 capitalize">{item.approval_status}</td>
                <td className="p-4 text-slate-500">{new Date(item.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {items.length === 0 && <tr><td className="p-4 text-slate-500" colSpan={5}>No audit events have been recorded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </main>
  );
}
