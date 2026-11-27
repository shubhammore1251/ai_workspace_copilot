import type { Metadata } from "next";
import { WorkspaceLayout } from "@/components/layouts/workspace-layout";

export default function WorkspaceRouteLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return <WorkspaceLayout>{children}</WorkspaceLayout>;
}

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};
