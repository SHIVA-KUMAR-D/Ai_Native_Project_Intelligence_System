"use client";

import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

type InviteRole = "developer" | "tester" | "client";
type InviteResult = {
  invite_code: string;
  role: InviteRole;
  email: string | null;
  expires_at: string;
};

export function TeamInvitePanel({ enabled }: { enabled: boolean }) {
  const [role, setRole] = useState<InviteRole>("developer");
  const [email, setEmail] = useState("");
  const [expiryDays, setExpiryDays] = useState(7);
  const [invite, setInvite] = useState<InviteResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!enabled) return null;

  async function createInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setInvite(null);
    setCopied(false);
    try {
      const token = window.localStorage.getItem("access_token") ?? "";
      const result = await apiRequest<InviteResult>("/auth/invitations", token, {
        method: "POST",
        body: JSON.stringify({
          role,
          email: email.trim() || null,
          expires_in_days: expiryDays,
        }),
      });
      setInvite(result);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create invite.");
    } finally {
      setBusy(false);
    }
  }

  async function copyInvite() {
    if (!invite) return;
    try {
      await navigator.clipboard.writeText(invite.invite_code);
      setCopied(true);
      setError("");
    } catch {
      setError("Clipboard access was blocked. Select and copy the invite code manually.");
    }
  }

  return (
    <section className="mt-8 rounded-2xl border border-cyan-200 bg-cyan-50/60 p-5">
      <h2 className="text-lg font-semibold text-slate-950">Invite your team</h2>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Create a one-time, role-bound invite. The code is shown only once.
      </p>
      <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={createInvite}>
        <label className="text-sm font-medium text-slate-700">
          Role
          <select
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
            onChange={(event) => setRole(event.target.value as InviteRole)}
            value={role}
          >
            <option value="developer">Developer</option>
            <option value="tester">Tester</option>
            <option value="client">Client</option>
          </select>
        </label>
        <label className="text-sm font-medium text-slate-700">
          Assign to email <span className="font-normal text-slate-500">(optional)</span>
          <input
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
            onChange={(event) => setEmail(event.target.value)}
            placeholder="teammate@example.com"
            type="email"
            value={email}
          />
        </label>
        <label className="text-sm font-medium text-slate-700">
          Expires in
          <select
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
            onChange={(event) => setExpiryDays(Number(event.target.value))}
            value={expiryDays}
          >
            <option value={1}>1 day</option>
            <option value={7}>7 days</option>
            <option value={14}>14 days</option>
            <option value={30}>30 days</option>
          </select>
        </label>
        <div className="flex items-end">
          <button
            className="w-full rounded-lg bg-slate-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-cyan-800 disabled:opacity-60"
            disabled={busy}
            type="submit"
          >
            {busy ? "Creating..." : "Create invite"}
          </button>
        </div>
      </form>
      {invite && (
        <div className="mt-4 rounded-xl border border-cyan-200 bg-white p-4">
          <p className="text-sm font-semibold text-slate-900">
            {invite.role[0].toUpperCase() + invite.role.slice(1)} invite
            {invite.email ? ` for ${invite.email}` : ""}
          </p>
          <p className="mt-1 break-all rounded-md bg-slate-50 p-3 font-mono text-sm text-slate-800">
            {invite.invite_code}
          </p>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-slate-500">
              Expires {new Date(invite.expires_at).toLocaleString()}
            </p>
            <button
              className="text-sm font-semibold text-cyan-800 hover:underline"
              onClick={() => void copyInvite()}
              type="button"
            >
              {copied ? "Copied" : "Copy code"}
            </button>
          </div>
        </div>
      )}
      {error && (
        <p className="mt-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
