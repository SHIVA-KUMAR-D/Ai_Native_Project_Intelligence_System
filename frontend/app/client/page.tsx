"use client";

import { FormEvent, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";

import { apiRequest } from "@/lib/api";

type Project = { id: string; name: string };
type ClientRequest = {
  id: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
};
type ClientSummary = {
  name: string;
  status: string;
  tracked_items: number;
  completed_items: number;
  milestones: number;
  completed_milestones: number;
};

export default function ClientPortalPage() {
  const [token, setToken] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [requests, setRequests] = useState<ClientRequest[]>([]);
  const [summary, setSummary] = useState<ClientSummary | null>(null);
  const [report, setReport] = useState("");
  const [reportBusy, setReportBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [language, setLanguage] = useState("English");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => {
      setToken(authToken);
      if (!authToken) {
        setError("Sign in to access the client portal.");
        return;
      }
      void apiRequest<Project[]>("/projects", authToken)
        .then((items) => {
          setProjects(items);
          if (items.length) setProjectId(items[0].id);
        })
        .catch((reason: unknown) =>
          setError(reason instanceof Error ? reason.message : "Could not load projects."),
        );
    });
  }, []);

  useEffect(() => {
    if (!token || !projectId) return;
    void Promise.all([
      apiRequest<ClientRequest[]>(`/projects/${projectId}/client-requests`, token),
      apiRequest<ClientSummary>(`/projects/${projectId}/client-summary`, token),
    ])
      .then(([requestItems, projectSummary]) => {
        setRequests(requestItems);
        setSummary(projectSummary);
      })
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load project progress."),
      );
  }, [projectId, token]);

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !projectId) return;
    try {
      const response = await apiRequest<{ title: string; indexing_warning: string | null }>(
        `/projects/${projectId}/client-requests`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ title, description, language }),
        },
      );
      setNotice(`Change request “${response.title}” submitted for review.`);
      if (response.indexing_warning) {
        setError(`Request saved, but project knowledge indexing failed: ${response.indexing_warning}`);
      }
      setTitle("");
      setDescription("");
      const updated = await apiRequest<ClientRequest[]>(
        `/projects/${projectId}/client-requests`,
        token,
      );
      setRequests(updated);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not submit request.");
    }
  }

  async function generateReport() {
    if (!token || !projectId) return;
    setReportBusy(true);
    setError("");
    try {
      const response = await apiRequest<{ status_report_markdown: string }>(
        `/projects/${projectId}/generate-report`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ audience: "CLIENT", language }),
        },
      );
      setReport(response.status_report_markdown);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not generate the report.");
    } finally {
      setReportBusy(false);
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-6 py-12">
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Client workspace</p>
      <h1 className="mt-3 text-3xl font-semibold text-slate-950">Project progress</h1>
      <p className="mt-2 max-w-2xl text-slate-600">
        A plain-language view of delivery progress and a direct way to share a change request.
      </p>
      {error && <p className="mt-5 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      {notice && <p className="mt-5 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
      <div className="mt-8 flex flex-wrap items-end gap-4">
        <label className="block text-sm font-medium text-slate-700">
          Project
          <select className="mt-2 block min-w-64 rounded-lg border border-slate-300 bg-white p-3" onChange={(event) => setProjectId(event.target.value)} value={projectId}>
            {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
        <label className="block text-sm font-medium text-slate-700">
          Language
          <select className="mt-2 block rounded-lg border border-slate-300 bg-white p-3" onChange={(event) => setLanguage(event.target.value)} value={language}>
            {["English", "Hindi", "Telugu", "German"].map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
      </div>
      <section className="mt-6 rounded-2xl border border-cyan-100 bg-cyan-50 p-6">
        <h2 className="text-lg font-semibold">Current progress</h2>
        <p className="mt-2 leading-7 text-slate-700">
          {summary?.tracked_items
            ? `${summary.completed_items} of ${summary.tracked_items} tracked delivery items are complete. ${summary.completed_milestones} of ${summary.milestones} milestones are complete. The team is working through the next planned activities.`
            : "Project delivery activities are being prepared."}
        </p>
        <button className="mt-4 rounded-lg border border-cyan-300 bg-white px-3 py-2 text-sm font-semibold text-cyan-950 disabled:opacity-50" disabled={reportBusy} onClick={() => void generateReport()} type="button">{reportBusy ? "Generating..." : `Generate report in ${language}`}</button>
      </section>
      {report && <section className="prose prose-slate mt-6 max-w-none rounded-2xl border border-slate-200 bg-white p-6"><ReactMarkdown>{report}</ReactMarkdown></section>}
      <section className="mt-10 grid gap-8 lg:grid-cols-2">
        <form className="rounded-2xl border border-slate-200 bg-white p-6" onSubmit={submitRequest}>
          <h2 className="text-xl font-semibold">Submit a change request</h2>
          <label className="mt-5 block text-sm font-medium">
            Request title
            <input className="mt-2 w-full rounded-lg border border-slate-300 p-3" maxLength={255} onChange={(event) => setTitle(event.target.value)} required value={title} />
          </label>
          <label className="mt-4 block text-sm font-medium">
            What would you like to change?
            <textarea className="mt-2 min-h-32 w-full rounded-lg border border-slate-300 p-3" maxLength={10000} onChange={(event) => setDescription(event.target.value)} required value={description} />
          </label>
          <button className="mt-4 rounded-lg bg-slate-950 px-4 py-2.5 font-semibold text-white" type="submit">Send for review</button>
        </form>
        <section>
          <h2 className="text-xl font-semibold">Request history</h2>
          <div className="mt-4 space-y-3">
            {requests.map((item) => (
              <article className="rounded-xl border border-slate-200 bg-white p-4" key={item.id}>
                <div className="flex items-center justify-between gap-3">
                  <h3 className="font-semibold">{item.title}</h3>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs capitalize">{item.status.replaceAll("_", " ")}</span>
                </div>
                <p className="mt-2 text-sm leading-6 text-slate-600">{item.description}</p>
                <p className="mt-3 text-xs text-slate-400">{new Date(item.created_at).toLocaleDateString()}</p>
              </article>
            ))}
            {requests.length === 0 && <p className="text-sm text-slate-600">No requests have been submitted for this project.</p>}
          </div>
        </section>
      </section>
    </main>
  );
}
