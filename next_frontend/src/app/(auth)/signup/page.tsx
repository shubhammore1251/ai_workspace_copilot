import Link from "next/link";
import { AuthLayout } from "@/components/auth-layout";
import { SignupForm } from "@/components/signup-form";

export default function SignupPage() {
  return <AuthLayout eyebrow="Get started" title="Create your account" description="Set up your workspace and give your support team a clearer path from ticket to resolution." headerAction={<p className="text-sm text-muted-foreground">Already registered? <Link href="/login" className="font-semibold text-primary hover:underline">Sign in</Link></p>}>
    <SignupForm />
  </AuthLayout>;
}
