import type { Metadata } from "next";
import { AuthLayout } from "@/components/layouts/auth-layout";
import type { ReactNode } from "react";

export default function AuthRouteLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return <AuthLayout>{children}</AuthLayout>;
}

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};