"use client";

import { ThemeProvider as NextThemesProvider, useTheme } from "next-themes";
import type { ReactNode } from "react";

export type Theme = "light" | "dark";

type AppTheme = {
  theme: Theme;
  resolvedTheme: Theme;
  setTheme: (theme: Theme) => void;
};

/**
 * Uses next-themes for pre-paint theme initialization and persistence while
 * preserving the application's existing useAppTheme() API.
 */
export function ThemeProvider({ children }: { children: ReactNode }) {
  return (
    <NextThemesProvider
      attribute="class"
      defaultTheme="dark"
      enableSystem={false}
      storageKey="support-copilot-theme"
    >
      {children}
    </NextThemesProvider>
  );
}

export function useAppTheme(): AppTheme {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const activeTheme: Theme =
    resolvedTheme === "light" || resolvedTheme === "dark"
      ? resolvedTheme
      : theme === "light"
        ? "light"
        : "dark";

  return {
    theme: activeTheme,
    resolvedTheme: activeTheme,
    setTheme: (nextTheme) => setTheme(nextTheme),
  };
}
