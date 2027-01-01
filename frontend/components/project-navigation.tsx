"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

export function ProjectNavigation({ projectId }: { projectId: string }) {
  const [role, setRole] = useState("");
  useEffect(() => {
    Promise.resolve().then(() => {
      setRole(window.localStorage.getItem("user_role")?.toLowerCase() ?? "");
    });
  }, []);

  const client = role === "client";
  const manager = role === "pm" || role === "admin";
  const links = [
    { href: `/projects/${projectId}`, label: "Dashboard", show: true },
    { href: `/projects/${projectId}/requirements`, label: "Requirements", show: true },
    { href: `/projects/${projectId}/tasks`, label: "Tasks & Plan", show: !client },
    { href: `/projects/${projectId}/documents`, label: "SDLC Docs & Reports", show: !client },
    { href: `/projects/${projectId}/health`, label: "Health & Risks", show: !client },
    { href: `/projects/${projectId}/presentation`, label: "Presentation", show: !client },
    { href: "/client", label: "Client Portal", show: client || manager },
    { href: "/audit-logs", label: "Audit Logs", show: manager },
  ];

  return (
    <nav className="mx-auto flex max-w-7xl items-center gap-6 overflow-x-auto px-6 py-4">
      {links.filter((link) => link.show).map((link) => (
        <Link className="shrink-0 text-sm font-medium text-slate-600 hover:text-cyan-800" href={link.href} key={link.href}>
          {link.label}
        </Link>
      ))}
    </nav>
  );
}
