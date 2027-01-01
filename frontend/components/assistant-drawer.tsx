"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import {
  apiRequest,
  type ChatHistoryItem,
  type ChatResponse,
  type Citation,
} from "@/lib/api";

type Message = {
  id: string;
  question: string;
  answer: string;
  citations: Citation[];
  requiresApproval: boolean;
};

const languages = ["English", "Hindi", "Telugu", "German"] as const;

export function AssistantDrawer({ projectId }: { projectId: string }) {
  const [open, setOpen] = useState(true);
  const [messages, setMessages] = useState<Message[]>([]);
  const [message, setMessage] = useState("");
  const [language, setLanguage] = useState<(typeof languages)[number]>("English");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = useCallback(async (authToken: string) => {
    try {
      const history = await apiRequest<ChatHistoryItem[]>(
        `/projects/${projectId}/chat/history`,
        authToken,
      );
      setMessages(
        history
          .slice()
          .reverse()
          .map((item) => ({
            id: item.id,
            question: item.message,
            answer: item.answer,
            citations: item.citations,
            requiresApproval: false,
          })),
      );
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load chat.");
    }
  }, [projectId]);

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => {
      setToken(authToken);
      if (authToken) void loadHistory(authToken);
    });
  }, [loadHistory]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = message.trim();
    if (!question || !token) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const response = await apiRequest<ChatResponse>(
        `/projects/${projectId}/chat`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ message: question, language }),
        },
      );
      setMessages((items) => [
        ...items,
        {
          id: crypto.randomUUID(),
          question,
          answer: response.answer,
          citations: response.citations,
          requiresApproval: response.requires_approval,
        },
      ]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Chat request failed.");
      setMessage(question);
    } finally {
      setBusy(false);
    }
  }

  return (
    <aside
      aria-label="Project AI assistant"
      className={`fixed bottom-0 right-0 top-14 z-30 flex flex-col border-l border-slate-200 bg-white shadow-2xl transition-[width] ${
        open ? "w-full sm:w-[25rem]" : "w-14"
      }`}
    >
      <button
        aria-expanded={open}
        className="flex h-14 items-center justify-between border-b border-slate-200 px-4 text-left font-semibold text-slate-900"
        onClick={() => setOpen((value) => !value)}
        type="button"
      >
        {open ? <><span>AI Assistant</span><span aria-hidden="true">›</span></> : "AI"}
      </button>
      {open && (
        <>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <p className="text-xs text-slate-500">Grounded in project knowledge</p>
            <label className="sr-only" htmlFor="assistant-language">Response language</label>
            <select
              className="rounded-lg border border-slate-200 px-2 py-1 text-sm"
              id="assistant-language"
              onChange={(event) =>
                setLanguage(event.target.value as (typeof languages)[number])
              }
              value={language}
            >
              {languages.map((item) => <option key={item}>{item}</option>)}
            </select>
          </div>
          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 && (
              <p className="rounded-xl bg-slate-50 p-4 text-sm leading-6 text-slate-600">
                Ask about approved requirements, project plans, or delivery
                evidence. Answers include the sources used.
              </p>
            )}
            {messages.map((item) => (
              <article className="space-y-2" key={item.id}>
                <p className="ml-8 rounded-2xl rounded-br-sm bg-slate-900 p-3 text-sm text-white">
                  {item.question}
                </p>
                <div className="rounded-2xl rounded-bl-sm bg-cyan-50 p-3 text-sm leading-6 text-slate-800">
                  <p>{item.answer}</p>
                  {item.requiresApproval && (
                    <p className="mt-2 font-semibold text-amber-800">
                      Manual approval required.
                    </p>
                  )}
                  {item.citations.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {item.citations.map((citation, index) => (
                        <CitationChip
                          citation={citation}
                          key={`${citation.source_id}-${index}`}
                        />
                      ))}
                    </div>
                  )}
                </div>
              </article>
            ))}
            {error && <p className="text-sm text-rose-700">{error}</p>}
          </div>
          <form className="border-t border-slate-200 p-3" onSubmit={submit}>
            <label className="sr-only" htmlFor="assistant-message">Message</label>
            <textarea
              className="min-h-24 w-full resize-y rounded-xl border border-slate-300 p-3 text-sm outline-none focus:border-cyan-700"
              id="assistant-message"
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Ask a project question..."
              value={message}
            />
            <button
              className="mt-2 w-full rounded-xl bg-cyan-800 px-4 py-2.5 font-semibold text-white disabled:opacity-50"
              disabled={busy || !token || !message.trim()}
              type="submit"
            >
              {busy ? "Thinking..." : "Send"}
            </button>
          </form>
        </>
      )}
    </aside>
  );
}

function CitationChip({ citation }: { citation: Citation }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div>
      <button
        aria-expanded={expanded}
        className="rounded-full border border-cyan-200 bg-white px-2.5 py-1 text-xs font-medium text-cyan-900 hover:bg-cyan-100"
        onClick={() => setExpanded((value) => !value)}
        title={citation.title}
        type="button"
      >
        {citation.source_type}: {citation.title}
      </button>
      {expanded && (
        <p className="mt-1 max-w-xs rounded-lg border border-cyan-100 bg-white p-2 text-xs leading-5 text-slate-700">
          {citation.snippet}
        </p>
      )}
    </div>
  );
}
