"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { authApi } from "@/lib/api/services/auth";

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
          router.replace("/dashboard");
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
    return (
      <main className="grid min-h-screen place-items-center bg-background">
        <div
          className="size-7 animate-spin rounded-full border-2 border-primary border-t-transparent"
          role="status"
          aria-label="Checking authentication"
        />
      </main>
    );
  }

  return <>{children}</>;
}
