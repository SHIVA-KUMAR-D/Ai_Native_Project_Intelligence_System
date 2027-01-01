import Link from "next/link";
import { ReactNode } from "react";

import { AssistantDrawer } from "@/components/assistant-drawer";
import { ProjectNavigation } from "@/components/project-navigation";

export default async function ProjectLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <div className="min-h-screen pr-14 sm:pr-[25rem]">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center">
          <Link className="shrink-0 px-6 font-semibold text-slate-950" href={`/projects/${id}`}>
            Project Intelligence
          </Link>
          <ProjectNavigation projectId={id} />
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>
      <AssistantDrawer projectId={id} />
    </div>
  );
}
