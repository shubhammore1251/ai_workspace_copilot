"use client";

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  authApi,
  type CurrentSessionResult,
} from "@/lib/api/services/auth";

type WorkspaceSessionContextValue = {
  session: CurrentSessionResult | null;
  isLoading: boolean;
  error: Error | null;
};

const WorkspaceSessionContext =
  createContext<WorkspaceSessionContextValue | null>(null);

export function WorkspaceSessionProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [session, setSession] = useState<CurrentSessionResult | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    let active = true;

    authApi
      .session()
      .then((result) => {
        if (!result?.user?.id || !result.session) {
          throw new Error("The session response is invalid.");
        }
        if (active) {
          setSession(result);
          setError(null);
        }
      })
      .catch((cause: unknown) => {
        if (active) {
          setSession(null);
          setError(
            cause instanceof Error
              ? cause
              : new Error("Unable to load the workspace session."),
          );
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const value = useMemo(
    () => ({ session, isLoading, error }),
    [session, isLoading, error],
  );

  return (
    <WorkspaceSessionContext.Provider value={value}>
      {children}
    </WorkspaceSessionContext.Provider>
  );
}

export function useWorkspaceSession() {
  const context = useContext(WorkspaceSessionContext);
  if (!context) {
    throw new Error(
      "useWorkspaceSession must be used within WorkspaceSessionProvider.",
    );
  }
  return context;
}
