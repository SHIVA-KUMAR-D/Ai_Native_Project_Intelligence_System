import { Suspense } from "react";

import { RequirementsBoard } from "@/components/requirements-board";

async function ResolvedRequirements({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <RequirementsBoard projectId={id} />;
}

export default function RequirementsPage(props: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<p className="text-slate-600">Loading requirements...</p>}>
      <ResolvedRequirements {...props} />
    </Suspense>
  );
}
