"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { authApi } from "@/lib/api/services/auth";
import { AppLoadingScreen } from "@/components/shared/app-loading-screen";

export default function OnboardingLayoutClient({
  children,
}: {
  children: ReactNode;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const debugToken = searchParams.get("debug_token");
  const debugValidated = useRef(false);
  const [authorized, setAuthorized] = useState(false);

  useEffect(() => {
    let active = true;
    authApi
      .session()
      .then(async (session) => {
        if (!session?.user?.id || !session.session)
          throw new Error("Invalid session");
        if (session.user.role === "admin") {
          if (debugValidated.current) {
            if (active) setAuthorized(true);
            return;
          }
          if (!debugToken) {
            router.replace("/admin");
            return;
          }
          await authApi.validateOnboardingDebugToken(debugToken);
          debugValidated.current = true;
          if (active) {
            setAuthorized(true);
            router.replace("/onboarding/knowledge");
          }
          return;
        }
        if (session.user.onboarding_status !== "pending") {
          router.replace("/dashboard");
          return;
        }
        if (active) setAuthorized(true);
      })
      .catch(() => {
        if (active) router.replace(debugToken ? "/admin" : "/login");
      });
    return () => {
      active = false;
    };
  }, [debugToken, router]);

  if (!authorized) return <AppLoadingScreen label="Checking your workspace" />;
  return <main className="min-h-screen bg-background">{children}</main>;
}
