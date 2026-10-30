"use client";

import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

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
  const purpose = params.get("purpose") === "signup" ? "signup" : "reset";
  const email = params.get("email") ?? "your email address";
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { code: "" },
  });
  const onSubmit = async (_values: Values) => {
    // TODO(auth): Verify the one-time code with the FastAPI backend.
    toast.info(
      "Demo verification only — connect the verification API before enabling this flow.",
    );
    router.push(purpose === "signup" ? "/login" : "/reset-password");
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
        <span className="font-medium text-foreground">{email}</span>.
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
        ) : (
          "Verify email"
        )}
      </Button>
      <button
        type="button"
        onClick={() =>
          toast.info(
            "Demo resend interaction — email delivery is not connected yet.",
          )
        }
        className="w-full text-center text-sm font-medium text-primary hover:underline"
      >
        Resend code
      </button>
    </form>
  );
}
