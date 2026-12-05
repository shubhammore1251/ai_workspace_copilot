import "@xyflow/react/dist/style.css";
import { notFound } from "next/navigation";
import { isDemoMode } from "@/lib/api/demo-adapter";
import { AgentStudio } from "@/components/demo/agent-studio/agent-studio";

export default function AgentStudioPage() {
  if (!isDemoMode) notFound();
  return <AgentStudio />;
}
