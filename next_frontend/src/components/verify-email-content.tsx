"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authApi } from "@/lib/api/services/auth";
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
  const [resending, setResending] = useState(false);
  const purpose = params.get("purpose") === "reset" ? "reset" : "signup";
  const email = params.get("email")?.trim().toLowerCase() ?? "";
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { code: "" },
  });

  const onSubmit = async ({ code }: Values) => {
    if (!email) {
      toast.error("Email address is missing. Please restart the process.");
      return;
    }
    try {
      if (purpose === "signup") {
        await authApi.verifyEmail({ email, code });
        toast.success("Email verified. Your workspace is ready to set up.");
        router.replace("/onboarding/knowledge");
      } else {
        router.push(
          `/reset-password?email=${encodeURIComponent(email)}&code=${encodeURIComponent(code)}`,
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
    if (!email || resending) return;
    setResending(true);
    try {
      if (purpose === "signup") await authApi.resendVerification(email);
      else await authApi.forgotPassword(email);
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
        <span className="font-medium text-foreground">
          {email || "your email address"}
        </span>
        .
      </p>
      <Button
        type="submit"
        disabled={isSubmitting || !email}
        className="h-12 w-full gap-2"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="size-4 animate-spin" />
            Verifying...
          </>
        ) : purpose === "signup" ? (
          "Verify email"
        ) : (
          "Continue"
        )}
      </Button>
      <button
        type="button"
        disabled={resending || !email}
        onClick={resend}
        className="w-full text-center text-sm font-medium text-primary hover:underline disabled:opacity-50"
      >
        {resending ? "Sending..." : "Resend code"}
      </button>
    </form>
  );
}
