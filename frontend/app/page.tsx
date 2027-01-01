"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { API_BASE_URL } from "@/lib/api";

type AuthResponse = {
  access_token: string;
  user: { full_name: string; role: string };
};
type RegistrationRole = "pm" | "developer" | "tester" | "client";

const fieldClass =
  "mt-2 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 outline-none focus:border-cyan-700";
const labelClass = "mt-4 block text-sm font-medium text-slate-700";

export default function Home() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("pm@example.com");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<RegistrationRole>("pm");
  const [companyName, setCompanyName] = useState("");
  const [projectName, setProjectName] = useState("");
  const [projectDescription, setProjectDescription] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [specialization, setSpecialization] = useState("full_stack");
  const [technologyStack, setTechnologyStack] = useState("");
  const [testingFocus, setTestingFocus] = useState("functional");
  const [testingTools, setTestingTools] = useState("");
  const [clientOrganization, setClientOrganization] = useState("");
  const [clientProjectReference, setClientProjectReference] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "register" && password !== confirmPassword) {
        throw new Error("The passwords do not match.");
      }

      let path = "/auth/login";
      let body: Record<string, unknown> = { email, password };
      if (mode === "register") {
        path = "/auth/register";
        body = { full_name: fullName, email, password, role };
        if (role === "pm") {
          body = {
            ...body,
            company_name: companyName,
            project_name: projectName,
            project_description: projectDescription,
            job_title: jobTitle || null,
          };
        } else if (role === "developer") {
          body = {
            ...body,
            invite_code: inviteCode,
            specialization,
            technology_stack: technologyStack
              .split(",")
              .map((item) => item.trim())
              .filter(Boolean),
          };
        } else if (role === "tester") {
          body = {
            ...body,
            invite_code: inviteCode,
            testing_focus: testingFocus,
            testing_tools: testingTools
              .split(",")
              .map((item) => item.trim())
              .filter(Boolean),
          };
        } else {
          body = {
            ...body,
            invite_code: inviteCode,
            client_organization: clientOrganization,
            client_project_reference: clientProjectReference || null,
          };
        }
      }

      const response = await fetch(`${API_BASE_URL}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = (await response.json().catch(() => null)) as
        | AuthResponse
        | { detail?: string | { msg?: string }[] }
        | null;
      if (!response.ok || !data || !("access_token" in data)) {
        const detail = data && "detail" in data ? data.detail : undefined;
        const message =
          typeof detail === "string"
            ? detail
            : Array.isArray(detail)
              ? detail.map((item) => item.msg).filter(Boolean).join(" ")
              : "";
        throw new Error(message || "Unable to continue. Please check the details and try again.");
      }
      window.localStorage.setItem("access_token", data.access_token);
      window.localStorage.setItem("user_role", data.user.role);
      window.dispatchEvent(new Event("project-intelligence-auth-change"));
      router.push("/projects");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to continue.");
    } finally {
      setBusy(false);
    }
  }

  function changeMode(nextMode: "login" | "register") {
    setMode(nextMode);
    setError("");
    setPassword("");
    setConfirmPassword("");
    if (nextMode === "register") setEmail("");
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
          className="max-h-[90vh] overflow-y-auto rounded-3xl border border-slate-200 bg-white p-8 shadow-xl shadow-slate-200/60"
          onSubmit={submit}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.15em] text-cyan-700">
                {mode === "login" ? "Welcome back" : "Get started"}
              </p>
              <h2 className="mt-2 text-2xl font-semibold text-slate-950">
                {mode === "login" ? "Sign in" : "Create your account"}
              </h2>
            </div>
            <button
              className="text-sm font-semibold text-cyan-800 hover:underline"
              onClick={() => changeMode(mode === "login" ? "register" : "login")}
              type="button"
            >
              {mode === "login" ? "Register" : "Sign in"}
            </button>
          </div>

          {mode === "register" && (
            <>
              <label className={labelClass}>
                Full name
                <input
                  autoComplete="name"
                  className={fieldClass}
                  minLength={2}
                  onChange={(event) => setFullName(event.target.value)}
                  required
                  value={fullName}
                />
              </label>
              <label className={labelClass}>
                Account role
                <select
                  className={fieldClass}
                  onChange={(event) => {
                    setRole(event.target.value as RegistrationRole);
                    setInviteCode("");
                  }}
                  value={role}
                >
                  <option value="pm">Project Manager</option>
                  <option value="developer">Developer</option>
                  <option value="tester">Tester</option>
                  <option value="client">Client</option>
                </select>
              </label>
              {role === "pm" && (
                <>
                  <label className={labelClass}>
                    Company or workspace name
                    <input
                      className={fieldClass}
                      minLength={2}
                      onChange={(event) => setCompanyName(event.target.value)}
                      required
                      value={companyName}
                    />
                  </label>
                  <label className={labelClass}>
                    First project name
                    <input
                      className={fieldClass}
                      minLength={2}
                      onChange={(event) => setProjectName(event.target.value)}
                      required
                      value={projectName}
                    />
                  </label>
                  <label className={labelClass}>
                    Project description
                    <textarea
                      className={fieldClass}
                      minLength={10}
                      onChange={(event) => setProjectDescription(event.target.value)}
                      required
                      rows={3}
                      value={projectDescription}
                    />
                  </label>
                  <label className={labelClass}>
                    Job title <span className="font-normal text-slate-500">(optional)</span>
                    <input
                      autoComplete="organization-title"
                      className={fieldClass}
                      onChange={(event) => setJobTitle(event.target.value)}
                      value={jobTitle}
                    />
                  </label>
                </>
              )}
              {role === "developer" && (
                <>
                  <label className={labelClass}>
                    PM-issued invite code
                    <input
                      autoComplete="off"
                      className={fieldClass}
                      minLength={20}
                      onChange={(event) => setInviteCode(event.target.value.trim())}
                      required
                      value={inviteCode}
                    />
                  </label>
                  <label className={labelClass}>
                    Specialization
                    <select
                      className={fieldClass}
                      onChange={(event) => setSpecialization(event.target.value)}
                      value={specialization}
                    >
                      <option value="frontend">Frontend</option>
                      <option value="backend">Backend</option>
                      <option value="full_stack">Full stack</option>
                      <option value="mobile">Mobile</option>
                      <option value="data_ai">Data / AI</option>
                      <option value="devops">DevOps</option>
                      <option value="other">Other</option>
                    </select>
                  </label>
                  <label className={labelClass}>
                    Technology stack <span className="font-normal text-slate-500">(comma-separated)</span>
                    <input
                      className={fieldClass}
                      onChange={(event) => setTechnologyStack(event.target.value)}
                      placeholder="TypeScript, Python, PostgreSQL"
                      value={technologyStack}
                    />
                  </label>
                </>
              )}
              {role === "tester" && (
                <>
                  <label className={labelClass}>
                    PM-issued invite code
                    <input
                      autoComplete="off"
                      className={fieldClass}
                      minLength={20}
                      onChange={(event) => setInviteCode(event.target.value.trim())}
                      required
                      value={inviteCode}
                    />
                  </label>
                  <label className={labelClass}>
                    Testing focus
                    <select
                      className={fieldClass}
                      onChange={(event) => setTestingFocus(event.target.value)}
                      value={testingFocus}
                    >
                      <option value="functional">Functional testing</option>
                      <option value="automation">Test automation</option>
                      <option value="performance">Performance</option>
                      <option value="security">Security testing</option>
                      <option value="accessibility">Accessibility</option>
                      <option value="other">Other</option>
                    </select>
                  </label>
                  <label className={labelClass}>
                    Testing tools <span className="font-normal text-slate-500">(comma-separated)</span>
                    <input
                      className={fieldClass}
                      onChange={(event) => setTestingTools(event.target.value)}
                      placeholder="Playwright, pytest"
                      value={testingTools}
                    />
                  </label>
                </>
              )}
              {role === "client" && (
                <>
                  <label className={labelClass}>
                    PM-issued invite code
                    <input
                      autoComplete="off"
                      className={fieldClass}
                      minLength={20}
                      onChange={(event) => setInviteCode(event.target.value.trim())}
                      required
                      value={inviteCode}
                    />
                  </label>
                  <label className={labelClass}>
                    Client organization
                    <input
                      className={fieldClass}
                      onChange={(event) => setClientOrganization(event.target.value)}
                      required
                      value={clientOrganization}
                    />
                  </label>
                  <label className={labelClass}>
                    Project reference <span className="font-normal text-slate-500">(optional)</span>
                    <input
                      className={fieldClass}
                      onChange={(event) => setClientProjectReference(event.target.value)}
                      value={clientProjectReference}
                    />
                  </label>
                </>
              )}
            </>
          )}

          <label className={labelClass}>
            Email
            <input
              autoComplete="username"
              className={fieldClass}
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label className={labelClass}>
            Password
            <input
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              className={fieldClass}
              minLength={mode === "register" ? 12 : undefined}
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </label>
          {mode === "register" && (
            <label className={labelClass}>
              Confirm password
              <input
                autoComplete="new-password"
                className={fieldClass}
                onChange={(event) => setConfirmPassword(event.target.value)}
                required
                type="password"
                value={confirmPassword}
              />
            </label>
          )}
          {error && (
            <p className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800" role="alert">
              {error}
            </p>
          )}
          <button
            className="mt-6 w-full rounded-xl bg-slate-950 px-4 py-3 font-semibold text-white transition hover:bg-cyan-800 disabled:opacity-60"
            disabled={busy}
            type="submit"
          >
            {busy
              ? mode === "register"
                ? "Creating account..."
                : "Signing in..."
              : mode === "register"
                ? "Create account"
                : "Continue"}
          </button>
          <p className="mt-4 text-center text-sm text-slate-500">
            {mode === "register" && role !== "pm"
              ? "Ask your project manager for a role-specific invite code."
              : mode === "register"
                ? "Your workspace and first project will be ready after registration."
                : "New to Project Intelligence? Create a workspace or join one by invite."}
          </p>
        </form>
      </div>
    </main>
  );
}
