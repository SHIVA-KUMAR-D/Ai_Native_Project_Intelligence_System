import { Suspense } from "react";

import { DocumentsWorkspace } from "@/components/documents-workspace";

async function ResolvedDocuments({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <DocumentsWorkspace projectId={id} />;
}

export default function DocumentsPage(props: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<p className="text-slate-600">Loading documents...</p>}><ResolvedDocuments {...props} /></Suspense>;
}
