"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiRequest, redirectToSignIn } from "@/lib/api";
import { TeamInvitePanel } from "@/components/team-invite-panel";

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
  const [role, setRole] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const token = window.localStorage.getItem("access_token") ?? "";
    if (!token) {
      redirectToSignIn();
      return;
    }
    Promise.resolve().then(() =>
      setRole(window.localStorage.getItem("user_role")?.toLowerCase() ?? ""),
    );
    void apiRequest<Project>(`/projects/${projectId}`, token)
      .then(setProject)
      .catch((reason: unknown) =>
        setError(reason instanceof Error ? reason.message : "Could not load project."),
      );
  }, [projectId]);

  if (error) return <p className="text-rose-700">{error}</p>;
  if (!project) return <p className="text-slate-600">Loading project...</p>;

  const isClient = role === "client";
  const isManager = role === "pm" || role === "admin";
  const features = [
    {
      href: `/projects/${projectId}/requirements`,
      title: "Requirements",
      description: "Review, approve, and analyze requirement changes.",
      show: true,
    },
    {
      href: `/projects/${projectId}/tasks`,
      title: "Tasks & Plan",
      description: "Track work, dependencies, and delivery milestones.",
      show: !isClient,
    },
    {
      href: `/projects/${projectId}/documents`,
      title: "SDLC Docs & Reports",
      description: "Generate and edit project documents and reports.",
      show: !isClient,
    },
    {
      href: `/projects/${projectId}/health`,
      title: "Health & Risks",
      description: "Review project health signals and active risks.",
      show: !isClient,
    },
    {
      href: `/projects/${projectId}/presentation`,
      title: "Presentation",
      description: "Present project status with interactive AI slides.",
      show: !isClient,
    },
    {
      href: "/client",
      title: "Client Portal",
      description: "View the client summary and change requests.",
      show: isClient || isManager,
    },
    {
      href: "/audit-logs",
      title: "Audit Logs",
      description: "Review approvals, AI actions, and audit history.",
      show: isManager,
    },
  ];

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
      <section className="mt-10">
        <h2 className="text-xl font-semibold text-slate-950">Project workspace</h2>
        <p className="mt-2 text-sm text-slate-600">
          Choose a feature to manage this project.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.filter((feature) => feature.show).map((feature) => (
            <Link
              className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-cyan-300 hover:shadow-sm"
              href={feature.href}
              key={feature.href}
            >
              <h3 className="font-semibold text-slate-950">{feature.title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                {feature.description}
              </p>
            </Link>
          ))}
        </div>
      </section>
      <TeamInvitePanel enabled={isManager} />
    </section>
  );
}
