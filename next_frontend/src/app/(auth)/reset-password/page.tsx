import Link from "next/link";
import { Suspense } from "react";
import { ResetPasswordForm } from "@/components/reset-password-form";
import { AuthLayout } from "@/components/auth-layout";
import { AuthFormSkeleton } from "@/components/shared/page-skeletons";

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
      <Suspense fallback={<AuthFormSkeleton />}>
        <ResetPasswordForm />
      </Suspense>
    </AuthLayout>
  );
}
