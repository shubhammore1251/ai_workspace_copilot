import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function AutomationBadge({
  children,
  className,
}: {
  children: ReactNode;
  className: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] leading-4 font-medium capitalize",
        className,
      )}
    >
      {children}
    </span>
  );
}