import { Suspense } from "react";

import { TasksBoard } from "@/components/tasks-board";

async function ResolvedTasks({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <TasksBoard projectId={id} />;
}

export default function TasksPage(props: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<p className="text-slate-600">Loading delivery plan...</p>}><ResolvedTasks {...props} /></Suspense>;
}
