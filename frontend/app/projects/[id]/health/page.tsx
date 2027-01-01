import { Suspense } from "react";

import { HealthDashboard } from "@/components/health-dashboard";

async function ResolvedHealthPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <HealthDashboard projectId={id} />;
}

export default function HealthPage(props: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<p className="text-slate-600">Loading health dashboard...</p>}>
      <ResolvedHealthPage {...props} />
    </Suspense>
  );
}
