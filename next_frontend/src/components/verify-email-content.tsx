"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authApi, type RouteAccessResult } from "@/lib/api/services/auth";
import { ApiRequestError } from "@/lib/api/errors";

const schema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, "Enter the 6-digit verification code."),
});
type Values = z.infer<typeof schema>;

export function VerifyEmailForm() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [access, setAccess] = useState<RouteAccessResult | null>(null);
  const [checking, setChecking] = useState(true);
  const [resending, setResending] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { code: "" },
  });

  useEffect(() => {
    let active = true;
    if (!token) {
      router.replace("/login");
      return;
    }
    authApi
      .validateRouteAccess(token)
      .then((result) => {
        if (!active) return;
        if (
          !result.valid ||
          !["email_verification", "password_reset"].includes(result.purpose)
        ) {
          router.replace("/login");
          return;
        }
        setAccess(result);
      })
      .catch(() => router.replace("/login"))
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [token, router]);

  const onSubmit = async ({ code }: Values) => {
    if (!access) return;
    try {
      if (access.purpose === "email_verification") {
        await authApi.verifyEmail({
          email: access.email,
          code,
          route_token: token,
        });
        toast.success("Email verified. Your workspace is ready to set up.");
        router.replace("/onboarding/knowledge");
      } else {
        const result = await authApi.verifyPasswordReset({
          email: access.email,
          code,
          route_token: token,
        });
        router.replace(
          `/reset-password?token=${encodeURIComponent(result.route_token)}`,
        );
      }
    } catch (error) {
      const message =
        error instanceof ApiRequestError
          ? error.message
          : "Unable to verify the code.";
      setError("code", { message });
      toast.error(message);
    }
  };

  const resend = async () => {
    if (!access || resending) return;
    setResending(true);
    try {
      const result =
        access.purpose === "email_verification"
          ? await authApi.resendVerification(access.email)
          : await authApi.forgotPassword(access.email);
      router.replace(
        `/verify-email?token=${encodeURIComponent(result.route_token)}`,
      );
      toast.success("A new code has been requested. Check your email.");
    } catch (error) {
      toast.error(
        error instanceof ApiRequestError
          ? error.message
          : "Unable to resend the code.",
      );
    } finally {
      setResending(false);
    }
  };

  if (checking || !access)
    return (
      <div className="flex h-40 items-center justify-center">
        <Loader2 className="size-5 animate-spin" />
      </div>
    );

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="code">Verification code</Label>
        <Input
          id="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          placeholder="000000"
          className="h-14 text-center text-xl tracking-[0.5em]"
          aria-invalid={!!errors.code}
          {...register("code", {
            onChange: (event) => {
              event.target.value = event.target.value
                .replace(/\D/g, "")
                .slice(0, 6);
            },
          })}
        />
        {errors.code && (
          <p role="alert" className="text-xs text-destructive">
            {errors.code.message}
          </p>
        )}
      </div>
      <p className="text-xs leading-5 text-muted-foreground">
        Enter the 6-digit code sent to{" "}
        <span className="font-medium text-foreground">{access.email}</span>.
      </p>
      <Button
        type="submit"
        disabled={isSubmitting}
        className="h-12 w-full gap-2"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="size-4 animate-spin" />
            Verifying...
          </>
        ) : access.purpose === "email_verification" ? (
          "Verify email"
        ) : (
          "Continue"
        )}
      </Button>
      <button
        type="button"
        disabled={resending}
        onClick={resend}
        className="w-full text-center text-sm font-medium text-primary hover:underline disabled:opacity-50"
      >
        {resending ? "Sending..." : "Resend code"}
      </button>
    </form>
  );
}
