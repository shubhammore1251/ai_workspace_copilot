"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { authApi } from "@/lib/api/services/auth";

export default function OnboardingLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [authorized, setAuthorized] = useState(false);

  useEffect(() => {
    let active = true;

    authApi.session()
      .then((session) => {
        if (!session?.user?.id || !session.session) throw new Error("Invalid session");
        if (active) setAuthorized(true);
      })
      .catch(() => {
        if (active) router.replace("/login");
      });

    return () => {
      active = false;
    };
  }, [router]);

  if (!authorized) {
    return <main className="grid min-h-screen place-items-center bg-background"><div className="size-7 animate-spin rounded-full border-2 border-primary border-t-transparent" role="status" aria-label="Checking session" /></main>;
  }

  return <main className="min-h-screen bg-background">{children}</main>;
}
