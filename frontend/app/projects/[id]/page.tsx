import { Suspense } from "react";
import { notFound } from "next/navigation";

import { ProjectDetails } from "@/components/project-details";

async function ResolvedProjectPage({ params }: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) notFound();
  return <ProjectDetails projectId={id} />;
}

export default function ProjectPage(props: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense fallback={<p className="text-slate-600">Loading project...</p>}>
      <ResolvedProjectPage {...props} />
    </Suspense>
  );
}
