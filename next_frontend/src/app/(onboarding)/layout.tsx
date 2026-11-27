import { Suspense, type ReactNode } from "react";
import { AppLoadingScreen } from "@/components/shared/app-loading-screen";
import OnboardingLayoutClient from "./onboarding-layout-client";

export default function OnboardingLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <Suspense fallback={<AppLoadingScreen label="Checking your workspace" />}>
      <OnboardingLayoutClient>{children}</OnboardingLayoutClient>
    </Suspense>
  );
}
