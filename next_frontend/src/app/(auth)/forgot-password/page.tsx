import Link from "next/link";

import { ForgotPasswordForm } from "@/components/forgot-password-form";
import { AuthLayout } from "@/components/auth-layout";

export default function ForgotPasswordPage() {
  return <AuthLayout eyebrow="Account recovery" title="Forgot your password?" description="Enter the work email associated with your account. We’ll guide you through the recovery process." headerAction={<p className="text-sm text-muted-foreground">Remembered it? <Link href="/login" className="font-semibold text-primary hover:underline">Sign in</Link></p>}>
    <ForgotPasswordForm />
    <p className="mt-6 text-center text-sm"><Link href="/login" className="font-medium text-muted-foreground transition-colors hover:text-foreground">Back to sign in</Link></p>
  </AuthLayout>;
}
