"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { authApi } from "@/lib/api/services/auth";
import { useTicketStore } from "@/store/ticket-store";

export function useLogout() {
  const router = useRouter();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = useCallback(async () => {
    if (isLoggingOut) return;

    setIsLoggingOut(true);

    try {
      await authApi.logout();
      useTicketStore.getState().resetTicketCounts();
      router.replace("/login");
      router.refresh();
    } catch {
      toast.error("Unable to sign out. Please try again.");
      setIsLoggingOut(false);
    }
  }, [isLoggingOut, router]);

  return { handleLogout, isLoggingOut };
}
