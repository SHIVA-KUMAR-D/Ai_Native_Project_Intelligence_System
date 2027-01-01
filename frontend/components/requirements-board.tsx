"use client";

import { FormEvent, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

type Requirement = {
  id: string;
  code: string;
  title: string;
  description: string;
  priority: string;
  status: string;
};
type Impact = {
  id: string;
  status: string;
  impact_report: {
    severity: string;
    estimated_delay_days: number;
    summary: string;
    affected_items: {
      entity_type: string;
      entity_id: string;
      impact_reason: string;
      recommended_action: string;
    }[];
    requires_retesting: boolean;
  };
};
type ClientRequest = { id: string; title: string; description: string; status: string };

export function RequirementsBoard({ projectId }: { projectId: string }) {
  const [token, setToken] = useState("");
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [clientRequests, setClientRequests] = useState<ClientRequest[]>([]);
  const [selected, setSelected] = useState<Requirement | null>(null);
  const [clientRequestId, setClientRequestId] = useState("");
  const [isManager, setIsManager] = useState(false);
  const [proposedDescription, setProposedDescription] = useState("");
  const [proposedTitle, setProposedTitle] = useState("");
  const [impact, setImpact] = useState<Impact | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => {
      setToken(authToken);
      const role = window.localStorage.getItem("user_role")?.toLowerCase();
      setIsManager(role === "pm" || role === "admin");
      if (!authToken) {
        setError("Sign in to view project requirements.");
        return;
      }
      void apiRequest<Requirement[]>(`/projects/${projectId}/requirements`, authToken)
        .then(setRequirements)
        .catch((reason: unknown) =>
          setError(reason instanceof Error ? reason.message : "Could not load requirements."),
        );
      if (role === "pm" || role === "admin") {
        void apiRequest<ClientRequest[]>(`/projects/${projectId}/client-requests`, authToken)
          .then(setClientRequests)
          .catch((reason: unknown) =>
            setError(reason instanceof Error ? reason.message : "Could not load client requests."),
          );
      }
    });
  }, [projectId]);

  async function analyzeChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !token) return;
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest<Impact>(
        `/requirements/${selected.id}/impact-analysis`,
        token,
        {
          method: "POST",
          body: JSON.stringify({
            proposed_title: proposedTitle || null,
            proposed_description: proposedDescription,
            client_request_id: clientRequestId || null,
          }),
        },
      );
      setImpact(result);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Impact analysis failed.");
    } finally {
      setBusy(false);
    }
  }

  async function decide(decision: "APPROVE" | "REJECT") {
    if (!impact || !token) return;
    setBusy(true);
    setError("");
    try {
      await apiRequest(`/requirement-changes/${impact.id}/decision`, token, {
        method: "POST",
        body: JSON.stringify({
          decision,
          rationale: decision === "APPROVE" ? "Approved after human impact review." : "Rejected after human impact review.",
        }),
      });
      setSelected(null);
      setClientRequestId("");
      setImpact(null);
      const rows = await apiRequest<Requirement[]>(
        `/projects/${projectId}/requirements`,
        token,
      );
      setRequirements(rows);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Decision could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Traceability</p>
      <h1 className="mt-3 text-3xl font-semibold text-slate-950">Requirements</h1>
      {error && <p className="mt-5 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      <div className="mt-6 overflow-x-auto rounded-2xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-600"><tr><th className="p-4">Code</th><th className="p-4">Requirement</th><th className="p-4">Priority</th><th className="p-4">Status</th><th className="p-4">Change</th></tr></thead>
          <tbody>
            {requirements.map((requirement) => (
              <tr className="border-t border-slate-100" key={requirement.id}>
                <td className="p-4 font-mono">{requirement.code}</td>
                <td className="p-4"><p className="font-semibold">{requirement.title}</p><p className="mt-1 max-w-xl text-slate-500">{requirement.description}</p></td>
                <td className="p-4 capitalize">{requirement.priority}</td>
                <td className="p-4 capitalize">{requirement.status.replaceAll("_", " ")}</td>
                <td className="p-4"><button className="rounded-lg border border-cyan-300 px-3 py-2 font-medium text-cyan-900" onClick={() => { setSelected(requirement); setProposedTitle(requirement.title); setProposedDescription(requirement.description); setImpact(null); }} type="button">Propose change</button></td>
              </tr>
            ))}
            {requirements.length === 0 && <tr><td className="p-4 text-slate-500" colSpan={5}>No requirements found.</td></tr>}
          </tbody>
        </table>
      </div>
      {isManager && (
        <section className="mt-10">
          <h2 className="text-xl font-semibold">Client change requests</h2>
          <div className="mt-4 grid gap-3">
            {clientRequests.map((item) => (
              <article className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4" key={item.id}>
                <div><h3 className="font-semibold">{item.title}</h3><p className="mt-1 text-sm text-slate-600">{item.description}</p></div>
                <button className="shrink-0 rounded-lg border border-cyan-300 px-3 py-2 text-sm font-medium text-cyan-900" onClick={() => {
                  const requirement = requirements.find((row) => row.status === "approved") ?? requirements[0];
                  if (!requirement) {
                    setError("Create or approve a requirement before analyzing a client request.");
                    return;
                  }
                  setSelected(requirement);
                  setClientRequestId(item.id);
                  setProposedTitle(item.title);
                  setProposedDescription(item.description);
                  setImpact(null);
                }} type="button">Analyze impact</button>
              </article>
            ))}
            {clientRequests.length === 0 && <p className="text-sm text-slate-500">No client requests are awaiting review.</p>}
          </div>
        </section>
      )}
      {selected && (
        <div className="fixed inset-0 z-40 flex items-center justify-center overflow-y-auto bg-slate-950/50 p-4" role="dialog" aria-modal="true" aria-labelledby="impact-title">
          <section className="my-auto max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div><h2 className="text-xl font-semibold" id="impact-title">Propose change · {selected.code}</h2><p className="mt-1 text-sm text-slate-500">Impact is analyzed against linked modules, tasks, dependencies, and tests. Nothing changes until approved.</p></div>
              <button aria-label="Close" className="rounded-lg px-3 py-1 text-xl hover:bg-slate-100" onClick={() => setSelected(null)} type="button">×</button>
            </div>
            <form className="mt-5 space-y-4" onSubmit={analyzeChange}>
              {clientRequestId && (
                <label className="block text-sm font-medium">Linked requirement
                  <select className="mt-2 w-full rounded-lg border border-slate-300 p-3" onChange={(event) => {
                    const requirement = requirements.find((row) => row.id === event.target.value);
                    if (requirement) setSelected(requirement);
                  }} value={selected.id}>
                    {requirements.map((requirement) => <option key={requirement.id} value={requirement.id}>{requirement.code} — {requirement.title}</option>)}
                  </select>
                </label>
              )}
              <label className="block text-sm font-medium">Updated title<input className="mt-2 w-full rounded-lg border border-slate-300 p-3" onChange={(event) => setProposedTitle(event.target.value)} value={proposedTitle} /></label>
              <label className="block text-sm font-medium">Proposed requirement<textarea className="mt-2 min-h-28 w-full rounded-lg border border-slate-300 p-3" onChange={(event) => setProposedDescription(event.target.value)} required value={proposedDescription} /></label>
              <button className="rounded-lg bg-slate-950 px-4 py-2.5 font-semibold text-white disabled:opacity-50" disabled={busy} type="submit">{busy ? "Analyzing..." : "Analyze impact"}</button>
            </form>
            {impact && (
              <div className="mt-6 border-t border-slate-200 pt-5">
                <div className="flex flex-wrap gap-3">
                  <span className="rounded-full bg-amber-100 px-3 py-1 text-sm font-semibold">{impact.impact_report.severity}</span>
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-sm">{impact.impact_report.estimated_delay_days} estimated delay days</span>
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-sm">{impact.impact_report.requires_retesting ? "Retesting recommended" : "Retesting not indicated"}</span>
                </div>
                <p className="mt-4 leading-6 text-slate-700">{impact.impact_report.summary}</p>
                <div className="mt-4 space-y-3">
                  {impact.impact_report.affected_items.map((item) => (
                    <article className="rounded-xl border border-slate-200 p-4" key={`${item.entity_type}-${item.entity_id}`}>
                      <p className="font-semibold">{item.entity_type} · {item.entity_id}</p>
                      <p className="mt-1 text-sm text-slate-600">{item.impact_reason}</p>
                      <p className="mt-2 text-sm"><span className="font-medium">Action:</span> {item.recommended_action}</p>
                    </article>
                  ))}
                  {impact.impact_report.affected_items.length === 0 && <p className="text-sm text-slate-500">No linked items were returned by the analysis.</p>}
                </div>
                <div className="mt-5 flex justify-end gap-3">
                  <button className="rounded-lg border border-rose-300 px-4 py-2.5 font-semibold text-rose-800 disabled:opacity-50" disabled={busy} onClick={() => void decide("REJECT")} type="button">Reject</button>
                  <button className="rounded-lg bg-emerald-700 px-4 py-2.5 font-semibold text-white disabled:opacity-50" disabled={busy} onClick={() => void decide("APPROVE")} type="button">Approve change</button>
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </section>
  );
}
