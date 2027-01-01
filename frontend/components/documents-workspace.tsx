"use client";

import { useCallback, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";

import { apiRequest } from "@/lib/api";

type Document = {
  id: string;
  title: string;
  doc_type: string;
  content: string;
  metadata: { slides?: Slide[] };
  created_at: string;
};
type Slide = {
  slide_number: number;
  title: string;
  bullets: string[];
  speaker_notes: string;
};

export function DocumentsWorkspace({ projectId }: { projectId: string }) {
  const [token, setToken] = useState("");
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selected, setSelected] = useState<Document | null>(null);
  const [draft, setDraft] = useState("");
  const [language, setLanguage] = useState("English");
  const [audience, setAudience] = useState("EXECUTIVE");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const loadDocuments = useCallback(async (authToken: string) => {
    if (!authToken) return;
    try {
      const rows = await apiRequest<Document[]>(`/projects/${projectId}/documents`, authToken);
      setDocuments(rows);
      setSelected(rows[0] ?? null);
      setDraft(rows[0]?.content ?? "");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load documents.");
    }
  }, [projectId]);

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => {
      setToken(authToken);
      if (!authToken) {
        setError("Sign in to access project documents.");
        return;
      }
      void loadDocuments(authToken);
    });
  }, [loadDocuments, projectId]);

  async function generate(path: "generate-sdlc" | "generate-report" | "generate-presentation") {
    setBusy(path);
    setError("");
    try {
      const result = await apiRequest<Record<string, unknown>>(
        `/projects/${projectId}/${path}`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ audience, language }),
        },
      );
      if (path === "generate-sdlc") {
        const document = {
          id: String(result.document_id),
          title: "Generated SDLC baseline",
          doc_type: "sdlc",
          content: String(result.content),
          metadata: {},
          created_at: new Date().toISOString(),
        } satisfies Document;
        await loadDocuments(token);
        setSelected(document);
        setDraft(document.content);
      } else {
        await loadDocuments(token);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Document generation failed.");
    } finally {
      setBusy("");
    }
  }

  async function saveDocument() {
    if (!selected || !token) return;
    setBusy("save");
    setError("");
    try {
      await apiRequest(`/documents/${selected.id}`, token, {
        method: "PATCH",
        body: JSON.stringify({ content: draft }),
      });
      setSelected({ ...selected, content: draft });
      await loadDocuments(token);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save document.");
    } finally {
      setBusy("");
    }
  }

  function download() {
    if (!selected) return;
    const blob = new Blob([selected.content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${selected.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.md`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section>
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Knowledge artifacts</p>
      <h1 className="mt-3 text-3xl font-semibold">SDLC Docs &amp; Reports</h1>
      <div className="mt-6 flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-4">
        <label className="text-sm font-medium">Audience<select className="mt-1 block rounded-lg border border-slate-300 p-2" onChange={(event) => setAudience(event.target.value)} value={audience}><option value="CLIENT">Client</option><option value="EXECUTIVE">Executive</option><option value="TECHNICAL_TEAM">Technical team</option></select></label>
        <label className="text-sm font-medium">Language<select className="mt-1 block rounded-lg border border-slate-300 p-2" onChange={(event) => setLanguage(event.target.value)} value={language}>{["English", "Hindi", "Telugu", "German"].map((item) => <option key={item}>{item}</option>)}</select></label>
        <button className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={Boolean(busy) || !token} onClick={() => void generate("generate-sdlc")} type="button">{busy === "generate-sdlc" ? "Generating..." : "Generate SDLC .md"}</button>
        <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold disabled:opacity-50" disabled={Boolean(busy) || !token} onClick={() => void generate("generate-report")} type="button">{busy === "generate-report" ? "Generating..." : "Generate status report"}</button>
        <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold disabled:opacity-50" disabled={Boolean(busy) || !token} onClick={() => void generate("generate-presentation")} type="button">{busy === "generate-presentation" ? "Generating..." : "Generate presentation"}</button>
      </div>
      {error && <p className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      <div className="mt-6 grid gap-6 lg:grid-cols-[16rem_1fr]">
        <aside className="space-y-2">
          {documents.map((item) => (
            <button className={`block w-full rounded-xl border p-3 text-left ${selected?.id === item.id ? "border-cyan-400 bg-cyan-50" : "border-slate-200 bg-white"}`} key={item.id} onClick={() => { setSelected(item); setDraft(item.content); }} type="button">
              <span className="block font-medium">{item.title}</span>
              <span className="block text-xs capitalize text-slate-500">{item.doc_type}</span>
              <time className="mt-1 block text-xs text-slate-400" dateTime={item.created_at}>
                {new Date(item.created_at).toLocaleString()}
              </time>
            </button>
          ))}
          {documents.length === 0 && <p className="text-sm text-slate-500">No generated documents yet.</p>}
        </aside>
        <article className="min-h-96 rounded-2xl border border-slate-200 bg-white p-6">
          {selected ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <h2 className="text-xl font-semibold">{selected.title}</h2>
                <div className="flex gap-2">
                  <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium disabled:opacity-50" disabled={Boolean(busy) || draft === selected.content} onClick={() => void saveDocument()} type="button">{busy === "save" ? "Saving..." : "Save edits"}</button>
                  <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium" onClick={download} type="button">Download .md</button>
                </div>
              </div>
              <div className="mt-5 grid gap-5 xl:grid-cols-2">
                <label className="text-sm font-medium text-slate-700">Markdown source
                  <textarea className="mt-2 min-h-96 w-full rounded-xl border border-slate-300 p-4 font-mono text-sm leading-6" onChange={(event) => setDraft(event.target.value)} value={draft} />
                </label>
                <div>
                  <p className="text-sm font-medium text-slate-700">Live preview</p>
                  <div className="prose prose-slate mt-2 min-h-96 max-w-none rounded-xl border border-slate-200 p-4">
                    <ReactMarkdown>{draft}</ReactMarkdown>
                  </div>
                </div>
              </div>
            </>
          ) : <p className="text-slate-500">Choose a document or generate an artifact.</p>}
        </article>
      </div>
    </section>
  );
}
