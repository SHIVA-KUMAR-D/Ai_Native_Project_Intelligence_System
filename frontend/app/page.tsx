"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { API_BASE_URL } from "@/lib/api";

type LoginResponse = {
  access_token: string;
  user: { full_name: string; role: string };
};

export default function Home() {
  const router = useRouter();
  const [email, setEmail] = useState("pm@example.com");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        throw new Error("Login failed. Check your credentials and try again.");
      }
      const data = (await response.json()) as LoginResponse;
      window.localStorage.setItem("access_token", data.access_token);
      window.localStorage.setItem("user_role", data.user.role);
      router.push("/projects");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl items-center px-6 py-12">
      <div className="grid w-full gap-12 md:grid-cols-[1.2fr_0.8fr]">
        <section className="flex flex-col justify-center">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">
            Project intelligence
          </p>
          <h1 className="mt-4 text-4xl font-semibold tracking-tight text-slate-950 md:text-5xl">
            Plan with evidence.
            <br />
            Deliver with clarity.
          </h1>
          <p className="mt-5 max-w-xl text-lg leading-8 text-slate-600">
            A shared workspace for requirements, delivery evidence, project
            health, and role-aware AI assistance.
          </p>
        </section>
        <form
          className="rounded-3xl border border-slate-200 bg-white p-8 shadow-xl shadow-slate-200/60"
          onSubmit={submit}
        >
          <h2 className="text-2xl font-semibold text-slate-950">Sign in</h2>
          <label className="mt-6 block text-sm font-medium text-slate-700">
            Email
            <input
              autoComplete="username"
              className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-cyan-700"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label className="mt-4 block text-sm font-medium text-slate-700">
            Password
            <input
              autoComplete="current-password"
              className="mt-2 w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-cyan-700"
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </label>
          {error && (
            <p className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">
              {error}
            </p>
          )}
          <button
            className="mt-6 w-full rounded-xl bg-slate-950 px-4 py-3 font-semibold text-white transition hover:bg-cyan-800 disabled:opacity-60"
            disabled={busy}
            type="submit"
          >
            {busy ? "Signing in..." : "Continue"}
          </button>
        </form>
      </div>
    </main>
  );
}
