import { Navbar } from "@/components/landing/navbar";
import { HeroSection } from "@/components/landing/hero-section";
import { WhoWeHelpSection } from "@/components/landing/who-we-help-section";
import { CapabilitiesSection } from "@/components/landing/capabilities-section";
import { IntegrationsSection } from "@/components/landing/integrations-section";
import { WorkflowSection } from "@/components/landing/workflow-section";
import { SecuritySection } from "@/components/landing/security-section";
import { CTASection } from "@/components/landing/cta-section";
import { Footer } from "@/components/landing/footer";
import { FAQSection } from "@/components/landing/faq-section";
import type { Metadata } from "next";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();

export const metadata: Metadata = {
  alternates: {
    canonical: "/",
  },
};

const structuredData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      name: "Support Copilot",
      ...(siteUrl ? { url: new URL(siteUrl).origin } : {}),
    },
    {
      "@type": "SoftwareApplication",
      name: "Support Copilot",
      applicationCategory: "BusinessApplication",
      operatingSystem: "Web",
      description:
        "An AI-assisted support operations workspace for ticket triage, prioritization, knowledge retrieval, response drafting, and human-reviewed actions.",
      featureList: [
        "Support ticket triage and prioritization",
        "Support knowledge retrieval",
        "Context-aware response drafts",
        "Human-reviewed actions and approvals",
        "Support workflow automation and insights",
      ],
      ...(siteUrl ? { url: new URL(siteUrl).origin } : {}),
    },
  ],
};

export default function HomePage() {
  return (
    <main className="sc-landing min-h-screen overflow-x-clip text-[#191827] dark:text-white">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(structuredData).replace(/</g, "\\u003c"),
        }}
      />
      <Navbar />
      <HeroSection />
      <WhoWeHelpSection />
      <IntegrationsSection />
      <CapabilitiesSection />
      <WorkflowSection />
      <SecuritySection />
      <FAQSection />
      <CTASection />
      <Footer />
    </main>
  );
}