"use client";

import { useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

type Project = {
  id: string;
  name: string;
  raw_description: string;
  status: string;
  target_start_date: string | null;
  target_end_date: string | null;
};

export function ProjectDetails({ projectId }: { projectId: string }) {
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token) {
      Promise.resolve().then(() => setError("Sign in to view this project."));
      return;
    }
    void apiRequest<Project>(`/projects/${projectId}`, token)
      .then(setProject)
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load project."),
      );
  }, [projectId]);

  if (error) return <p className="text-rose-700">{error}</p>;
  if (!project) return <p className="text-slate-600">Loading project...</p>;

  return (
    <section>
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">
        {project.status}
      </p>
      <h1 className="mt-3 text-3xl font-semibold text-slate-950">{project.name}</h1>
      <p className="mt-4 max-w-3xl leading-7 text-slate-600">{project.raw_description}</p>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Target start</p>
          <p className="mt-1 font-medium">{project.target_start_date ?? "Not scheduled"}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Target finish</p>
          <p className="mt-1 font-medium">{project.target_end_date ?? "Not scheduled"}</p>
        </div>
      </div>
    </section>
  );
}
