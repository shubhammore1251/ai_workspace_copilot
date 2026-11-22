"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authApi } from "@/lib/api/services/auth";
import { ApiRequestError } from "@/lib/api/errors";

const plainTextName = (label: string) =>
  z
    .string()
    .trim()
    .min(2, `Enter your ${label}.`)
    .max(
      120,
      `${label === "name" ? "Name" : "Workspace name"} must be 120 characters or fewer.`,
    )
    .refine(
      (value) => !/<\s*\/?\s*[a-z!][^>]*>/i.test(value),
      "HTML markup is not allowed.",
    );

const schema = z
  .object({
    name: plainTextName("name"),
    email: z.string().trim().email("Enter a valid email address."),
    workspaceName: plainTextName("workspace name"),
    password: z
      .string()
      .min(12, "Use at least 12 characters.")
      .max(128, "Password must be 128 characters or fewer."),
    confirmPassword: z.string(),
  })
  .refine((v) => v.password === v.confirmPassword, {
    path: ["confirmPassword"],
    message: "Passwords do not match.",
  });
type Values = z.infer<typeof schema>;

export function SignupForm() {
  const router = useRouter();
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const handleTogglePasswordVisibility = () =>
    setShowPassword((visible) => !visible);
  const handleToggleConfirmationVisibility = () =>
    setShowConfirmation((visible) => !visible);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: "",
      email: "",
      workspaceName: "",
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = async (values: Values) => {
    try {
      await authApi.register({
        full_name: values.name.trim(),
        email: values.email.trim().toLowerCase(),
        password: values.password,
        workspace_name: values.workspaceName.trim(),
      });
      toast.success(
        "Account created. Check your email for the verification code.",
      );
      router.push(
        `/verify-email?email=${encodeURIComponent(values.email.trim().toLowerCase())}&purpose=signup`,
      );
    } catch (error) {
      const message =
        error instanceof ApiRequestError
          ? error.message
          : "Unable to create your account. Please try again.";
      setError("root", { message });
    }
  };

  const focusFirstInvalidField = () => {
    window.requestAnimationFrame(() => {
      const firstInvalid = document.querySelector<HTMLElement>(
        'form [aria-invalid="true"]',
      );
      firstInvalid?.scrollIntoView({ behavior: "smooth", block: "center" });
      firstInvalid?.focus();
    });
  };

  return (
    <form
      onSubmit={handleSubmit(onSubmit, focusFirstInvalidField)}
      noValidate
      className="space-y-4"
    >
      <div className="space-y-2">
        <Label htmlFor="name">Full name</Label>
        <Input
          id="name"
          autoComplete="name"
          placeholder="Your name"
          maxLength={120}
          className="h-11"
          aria-invalid={!!errors.name}
          {...register("name")}
        />
        {errors.name && (
          <p role="alert" className="text-xs text-destructive">
            {errors.name.message}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="email">Work email</Label>
        <Input
          id="email"
          type="email"
          autoComplete="email"
          placeholder="you@company.com"
          maxLength={320}
          className="h-11"
          aria-invalid={!!errors.email}
          {...register("email")}
        />
        {errors.email && (
          <p role="alert" className="text-xs text-destructive">
            {errors.email.message}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="workspaceName">Workspace name</Label>
        <Input
          id="workspaceName"
          autoComplete="organization"
          placeholder="Your company or workspace"
          maxLength={120}
          className="h-11"
          aria-invalid={!!errors.workspaceName}
          {...register("workspaceName")}
        />
        {errors.workspaceName && (
          <p role="alert" className="text-xs text-destructive">
            {errors.workspaceName.message}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="password">Password</Label>
        <div className="relative">
          <Input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="new-password"
            placeholder="At least 12 characters"
            minLength={12}
            maxLength={128}
            className="h-11 pr-12"
            aria-invalid={!!errors.password}
            {...register("password")}
          />
          <button
            type="button"
            onClick={handleTogglePasswordVisibility}
            aria-label={showPassword ? "Hide password" : "Show password"}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
          >
            {showPassword ? (
              <EyeOff className="size-4" />
            ) : (
              <Eye className="size-4" />
            )}
          </button>
        </div>
        {errors.password && (
          <p role="alert" className="text-xs text-destructive">
            {errors.password.message}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="confirmPassword">Confirm password</Label>
        <div className="relative">
          <Input
            id="confirmPassword"
            type={showConfirmation ? "text" : "password"}
            autoComplete="new-password"
            placeholder="Re-enter your password"
            maxLength={128}
            className="h-11 pr-12"
            aria-invalid={!!errors.confirmPassword}
            {...register("confirmPassword")}
          />
          <button
            type="button"
            onClick={handleToggleConfirmationVisibility}
            aria-label={showConfirmation ? "Hide password" : "Show password"}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
          >
            {showConfirmation ? (
              <EyeOff className="size-4" />
            ) : (
              <Eye className="size-4" />
            )}
          </button>
        </div>
        {errors.confirmPassword && (
          <p role="alert" className="text-xs text-destructive">
            {errors.confirmPassword.message}
          </p>
        )}
      </div>

      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}

      <Button
        type="submit"
        disabled={isSubmitting}
        className="mt-2 h-12 w-full gap-2"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="size-4 animate-spin" />
            Creating account...
          </>
        ) : (
          "Create account"
        )}
      </Button>

      <p className="text-center text-xs leading-5 text-muted-foreground">
        By creating an account, you agree to our terms of service and privacy
        policy.
      </p>
      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link
          href="/login"
          className="font-semibold text-primary hover:underline"
        >
          Sign in
        </Link>
      </p>
    </form>
  );
}
