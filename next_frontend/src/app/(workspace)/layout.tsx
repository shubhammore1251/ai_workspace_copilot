// src/app/(workspace)/layout.tsx
import type { Metadata } from "next";
import { Suspense } from "react";
import { cookies } from "next/headers";
import { WorkspaceLayout } from "@/components/layouts/workspace-layout";

async function DynamicWorkspaceMarker() {
  // Ensures Next.js Cache Components recognizes the workspace shell as
  // partially dynamic (cookie-authenticated) during SSR, even while the
  // client WorkspaceShell shows the initial loading screen.
  await cookies();
  return null;
}

export default function WorkspaceRouteLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <Suspense fallback={null}>
        <DynamicWorkspaceMarker />
      </Suspense>
      <WorkspaceLayout>{children}</WorkspaceLayout>
    </>
  );
}

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};
