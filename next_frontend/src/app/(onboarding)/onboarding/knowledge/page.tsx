import { KnowledgeOnboarding } from "@/components/onboarding/knowledge-onboarding";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Add Company Knowledge | Support Copilot",
  description:
    "Upload company documents to give your AI support assistant a foundation of knowledge.",
  robots: { index: false, follow: false },
};

export default function KnowledgeOnboardingPage() {
  return <KnowledgeOnboarding />;
}
