import { AuthLayout } from "@/components/layouts/auth-layout";
import type { ReactNode } from "react";


export default function AuthRouteLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return <AuthLayout>{children}</AuthLayout>;
}
