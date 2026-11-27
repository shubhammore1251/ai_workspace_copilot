"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { authApi } from "@/lib/api/services/auth";
import { AppLoadingScreen } from "@/components/shared/app-loading-screen";

export function AuthLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [checkingSession, setCheckingSession] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);

  useEffect(() => {
    let active = true;

    authApi
      .session()
      .then((currentSession) => {
        if (!currentSession?.user?.id || !currentSession.session) {
          throw new Error("The session response is invalid.");
        }

        if (active) {
          setAuthenticated(true);
          router.replace(
            currentSession.user.role === "admin"
              ? "/admin"
              : currentSession.user.onboarding_status === "pending"
                ? "/onboarding/knowledge"
                : "/dashboard",
          );
        }
      })
      .catch(() => {
        if (active) setAuthenticated(false);
      })
      .finally(() => {
        if (active) setCheckingSession(false);
      });

    return () => {
      active = false;
    };
  }, [router]);

  if (checkingSession || authenticated) {
    return <AppLoadingScreen label="Checking your account" />;
  }

  return <>{children}</>;
}
