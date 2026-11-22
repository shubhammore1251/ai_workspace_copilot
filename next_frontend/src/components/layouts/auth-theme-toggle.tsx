"use client";

import { useEffect, useState } from "react";
import { useAppTheme } from "@/components/providers/theme-provider";
import { Moon, Sun } from "lucide-react";

export function AuthThemeToggle() {
  const { theme, setTheme } = useAppTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div
        aria-hidden="true"
        className="h-9 w-9 rounded-full border border-border"
      />
    );
  }

  const isDark = theme === "dark";
  const handleToggleTheme = () => setTheme(isDark ? "light" : "dark");

  return (
    <button
      type="button"
      onClick={handleToggleTheme}
      aria-label={`Switch to ${isDark ? "light" : "dark"} mode`}
      className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-background text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
    >
      {isDark ? <Sun size={17} /> : <Moon size={17} />}
    </button>
  );
}