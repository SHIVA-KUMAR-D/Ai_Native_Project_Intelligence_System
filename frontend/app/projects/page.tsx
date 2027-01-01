"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiRequest } from "@/lib/api";

type Project = {
  id: string;
  name: string;
  status: string;
  health_score: number | null;
};

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token) {
      Promise.resolve().then(() => setError("Sign in to view your projects."));
      return;
    }
    void apiRequest<Project[]>("/projects", token)
      .then(setProjects)
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load projects."),
      );
  }, []);

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-6 py-16">
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">
        Workspace
      </p>
      <h1 className="mt-3 text-3xl font-semibold text-slate-950">Projects</h1>
      {error && (
        <div className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-5">
          <p className="text-sm text-amber-900">{error}</p>
          <Link
            className="mt-4 inline-flex rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-cyan-800"
            href="/"
          >
            Go to sign in
          </Link>
        </div>
      )}
      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {projects.map((project) => (
          <Link
            className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:border-cyan-300"
            href={`/projects/${project.id}`}
            key={project.id}
          >
            <h2 className="text-xl font-semibold text-slate-950">{project.name}</h2>
            <p className="mt-2 text-sm capitalize text-slate-600">{project.status}</p>
            <p className="mt-5 text-sm text-slate-500">
              Health {project.health_score === null ? "not measured" : `${project.health_score}%`}
            </p>
          </Link>
        ))}
        {!error && projects.length === 0 && (
          <p className="text-sm text-slate-600">No projects are available yet.</p>
        )}
      </div>
    </main>
  );
}
