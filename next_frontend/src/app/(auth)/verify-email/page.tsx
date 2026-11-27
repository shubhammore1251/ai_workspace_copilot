import Link from "next/link";
import { Suspense } from "react";
import { AuthLayout } from "@/components/auth-layout";
import { VerifyEmailForm } from "@/components/verify-email-content";
import { AuthFormSkeleton } from "@/components/shared/page-skeletons";

function VerifyEmailContent() {
  return (
    <AuthLayout
      eyebrow="Email verification"
      title="Check your inbox"
      description="Verify your email address to continue. This helps keep your Support Copilot account secure."
      headerAction={
        <p className="text-sm text-muted-foreground">
          Need help?{" "}
          <Link
            href="/login"
            className="font-semibold text-primary hover:underline"
          >
            Sign in
          </Link>
        </p>
      }
    >
       <Suspense fallback={<AuthFormSkeleton />}>
        <VerifyEmailForm />
      </Suspense>
    </AuthLayout>
  );
}

export default function VerifyEmailPage() {
  return <VerifyEmailContent />;
}
