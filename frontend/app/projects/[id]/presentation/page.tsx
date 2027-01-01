import { Suspense } from "react";

import { Presenter } from "@/components/presenter";

async function ResolvedPresentation({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Presenter projectId={id} />;
}

export default function PresentationPage(props: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<p className="text-slate-600">Loading presenter...</p>}><ResolvedPresentation {...props} /></Suspense>;
}
