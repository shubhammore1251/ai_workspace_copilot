import Link from "next/link";
import { Suspense } from "react";
import { ResetPasswordForm } from "@/components/reset-password-form";
import { AuthLayout } from "@/components/auth-layout";

export default function ResetPasswordPage() {
  return (
    <AuthLayout
      eyebrow="Account recovery"
      title="Create a new password"
      description="Choose a strong password you haven’t used for this account before."
      headerAction={
        <p className="text-sm text-muted-foreground">
          <Link
            href="/login"
            className="font-semibold text-primary hover:underline"
          >
            Back to sign in
          </Link>
        </p>
      }
    >
      <Suspense
        fallback={<div className="h-48 animate-pulse rounded-lg bg-muted" />}
      >
        <ResetPasswordForm />
      </Suspense>
    </AuthLayout>
  );
}
