import { Navbar } from "@/components/landing/navbar";
import { HeroSection } from "@/components/landing/hero-section";
import { WhoWeHelpSection } from "@/components/landing/who-we-help-section";
import { CapabilitiesSection } from "@/components/landing/capabilities-section";
import { WorkflowSection } from "@/components/landing/workflow-section";
import { SecuritySection } from "@/components/landing/security-section";
import { CTASection } from "@/components/landing/cta-section";
import { Footer } from "@/components/landing/footer";

export default function HomePage() {
  return (
    <main className="min-h-screen overflow-x-hidden bg-white text-[#191827] dark:bg-[#11101a] dark:text-white">
      <Navbar />
      <HeroSection />
      <WhoWeHelpSection />
      <CapabilitiesSection />
      <WorkflowSection />
      <SecuritySection />
      <CTASection />
      <Footer />
    </main>
  );
}
