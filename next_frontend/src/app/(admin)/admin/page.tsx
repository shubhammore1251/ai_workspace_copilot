"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ShieldCheck,
  LockKeyhole,
  RefreshCw,
  LogOut,
  ChartNoAxesCombined,
} from "lucide-react";
import Link from "next/link";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import {
  adminApi,
  type AdminMfaStatus,
  type SecurityIncident,
  type AdminPlatformOverview,
  type AdminUsageTicket,
} from "@/lib/api/services/admin";
import { formatCompactNumber, formatUsd } from "@/lib/format-metrics";
import { authApi } from "@/lib/api/services/auth";

type UsageSummary = {
  total_tokens?: number;
  input_tokens?: number;
  output_tokens?: number;
  estimated_cost_usd?: number | null;
  invocations?: number;
  daily?: Array<{
    date: string;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    estimated_cost_usd: number | null;
  }>;
  monthly?: Array<{
    month: string;
    total_tokens: number;
    estimated_cost_usd: number | null;
  }>;
  ticket_efficiency?: {
    tickets_with_usage: number;
    average_tokens_per_ticket: number;
    average_cost_per_ticket_usd: number | null;
    average_calls_per_ticket: number;
  };
};

export default function AdminPage() {
  const router = useRouter();
  const { session, isLoading } = useWorkspaceSession();
  const [mfa, setMfa] = useState<AdminMfaStatus | null>(null);
  const [secret, setSecret] = useState("");
  const [code, setCode] = useState("");
  const [incidents, setIncidents] = useState<SecurityIncident[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [overview, setOverview] = useState<AdminPlatformOverview | null>(null);
  const [qrCode, setQrCode] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [recentTickets, setRecentTickets] = useState<AdminUsageTicket[]>([]);
  const [passwordCodeRequested, setPasswordCodeRequested] = useState(false);
  const [passwordCode, setPasswordCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [replacementSecret, setReplacementSecret] = useState("");
  const [replacementQr, setReplacementQr] = useState<string | null>(null);
  const [replacementCode, setReplacementCode] = useState("");

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    try {
      const [incidentRows, usageSummary, platformOverview, ticketPage] =
        await Promise.all([
          adminApi.incidents(),
          adminApi.llmUsage(30),
          adminApi.overview(),
          adminApi.usageTickets({ page: 1, page_size: 5, days: 30 }),
        ]);
      setIncidents(incidentRows);
      setUsage(usageSummary);
      setOverview(platformOverview);
      setRecentTickets(
        Array.isArray(ticketPage?.items) ? ticketPage.items : [],
      );
    } catch {
      toast.error(
        "Unable to load admin data. Verify your administrator session.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isLoading) return;
    if (session?.user?.role !== "admin") {
      router.replace("/dashboard");
      return;
    }
    adminApi
      .mfaStatus()
      .then(setMfa)
      .catch(() => router.replace("/dashboard"));
  }, [isLoading, router, session]);

  useEffect(() => {
    if (mfa?.mfa_verified) void loadAdminData();
  }, [mfa, loadAdminData]);

  async function handleSetup() {
    try {
      const result = await adminApi.setupMfa();
      setSecret(result.secret);
      setQrCode(result.qr_code_data_url);
      toast.success(
        "Scan the QR code in your authenticator app, then verify the code.",
      );
    } catch {
      toast.error("Unable to start administrator MFA setup.");
    }
  }

  async function handleVerify() {
    try {
      if (mfa?.mfa_enabled) await adminApi.challengeMfa(code);
      else await adminApi.verifyMfa(code);
      setCode("");
      const next = await adminApi.mfaStatus();
      setMfa(next);
      toast.success("Administrator MFA verified.");
    } catch {
      toast.error("Invalid code or MFA verification failed.");
    }
  }

  async function handleLogout() {
    try {
      await authApi.logout();
      router.replace("/login");
    } catch {
      toast.error("Unable to sign out.");
    }
  }

  async function handleIncidentStatus(id: string, status: string) {
    try {
      await adminApi.updateIncident(id, status);
      await loadAdminData();
    } catch {
      toast.error("Unable to update incident.");
    }
  }

  async function handleRequestPasswordReset() {
    try {
      await adminApi.requestPasswordReset();
      setPasswordCodeRequested(true);
      toast.success("A verification code has been sent to your admin email.");
    } catch {
      toast.error("Unable to send the password reset code.");
    }
  }

  async function handleConfirmPasswordReset() {
    if (
      newPassword.length < 12 ||
      passwordCode.length !== 6 ||
      newPassword !== confirmNewPassword
    ) {
      toast.error(
        "Enter a valid code, matching passwords, and at least 12 password characters.",
      );
      return;
    }
    try {
      await adminApi.confirmPasswordReset(passwordCode, newPassword);
      toast.success("Password updated. Please sign in again.");
      window.location.assign("/login");
    } catch {
      toast.error("Password reset failed. Check the code and try again.");
    }
  }

  async function handleStartMfaReplacement() {
    try {
      const result = await adminApi.setupMfaReplacement();
      setReplacementSecret(result.secret);
      setReplacementQr(result.qr_code_data_url);
      setReplacementCode("");
      toast.success("Scan the new QR code, then verify it.");
    } catch {
      toast.error(
        "Unable to start authenticator replacement. Re-authenticate if your MFA session expired.",
      );
    }
  }

  async function handleVerifyMfaReplacement() {
    try {
      await adminApi.verifyMfaReplacement(replacementCode);
      setReplacementSecret("");
      setReplacementQr(null);
      setReplacementCode("");
      toast.success("Authenticator replaced successfully.");
    } catch {
      toast.error("The new authenticator code is invalid.");
    }
  }

  if (isLoading || !session) return null;
  if (session.user.role !== "admin") return null;

  if (!mfa)
    return (
      <div className="p-8 text-sm text-muted-foreground">
        Checking administrator access…
      </div>
    );

  if (!mfa.mfa_verified) {
    return (
      <div className="mx-auto max-w-xl space-y-6 py-10">
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-xl bg-primary/10 text-primary">
            <LockKeyhole />
          </span>
          <div>
            <h1 className="text-2xl font-semibold">
              Administrator verification
            </h1>
            <p className="text-sm text-muted-foreground">
              Verify with your authenticator app to continue.
            </p>
          </div>
        </div>
        {!mfa.mfa_enabled && (
          <Card>
            <CardHeader>
              <CardTitle>Set up authenticator MFA</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Button onClick={handleSetup}>
                Generate authenticator secret
              </Button>
              {secret && (
                <div className="rounded-lg border p-4 text-sm">
                  <p className="mb-2 font-medium">
                    Scan with your authenticator app
                  </p>
                  {qrCode && (
                    <img
                      src={qrCode}
                      alt="Authenticator enrollment QR code"
                      className="mx-auto size-52 rounded-md border bg-white p-2"
                    />
                  )}
                  <p className="text-xs text-muted-foreground">
                    Or enter this setup key manually:
                  </p>
                  <code className="break-all">{secret}</code>
                </div>
              )}
            </CardContent>
          </Card>
        )}
        <Card>
          <CardHeader>
            <CardTitle>
              {mfa.mfa_enabled ? "Enter verification code" : "Confirm setup"}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <Input
              inputMode="numeric"
              maxLength={6}
              placeholder="6-digit authenticator code"
              value={code}
              onChange={(event) =>
                setCode(event.target.value.replace(/\D/g, ""))
              }
            />
            <Button
              className="w-full"
              disabled={code.length !== 6 || (!mfa.mfa_enabled && !secret)}
              onClick={handleVerify}
            >
              Verify and continue
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const totalTokens = usage?.total_tokens ?? 0;
  const totalCost = usage?.estimated_cost_usd ?? null;
  const dailyUsage = usage?.daily ?? [];

  return (
    <div className="space-y-6">
      <div className="flex justify-end">
        <Button asChild variant="outline" size="sm">
          <Link href="/admin/usage-limits">Usage limits & access</Link>
        </Button>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-5 text-primary" />
            <h1 className="text-2xl font-semibold">Admin overview</h1>
          </div>
          <p className="text-sm text-muted-foreground">
            Security monitoring and LLM consumption.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={loadAdminData} disabled={loading}>
            <RefreshCw className="mr-2 size-4" />
            Refresh
          </Button>
          <Button variant="outline" onClick={handleLogout}>
            <LogOut className="mr-2 size-4" />
            Sign out
          </Button>
        </div>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Registered users
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {overview?.total_users ?? "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Workspaces
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {overview?.total_workspaces ?? "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Tickets generated
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {overview?.total_tickets ?? "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Security incidents
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {overview?.total_security_incidents ?? incidents.length}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Tokens consumed
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {formatCompactNumber(totalTokens)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Estimated LLM cost (USD)
            </CardTitle>
          </CardHeader>
          <CardContent className="text-3xl font-semibold">
            {formatUsd(totalCost)}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Average tokens / ticket
            </CardTitle>
          </CardHeader>
          <CardContent className="text-2xl font-semibold">
            {formatCompactNumber(
              usage?.ticket_efficiency?.average_tokens_per_ticket ?? 0,
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Average cost / ticket
            </CardTitle>
          </CardHeader>
          <CardContent className="text-2xl font-semibold">
            {formatUsd(usage?.ticket_efficiency?.average_cost_per_ticket_usd)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-muted-foreground">
              Average LLM calls / ticket
            </CardTitle>
          </CardHeader>
          <CardContent className="text-2xl font-semibold">
            {usage?.ticket_efficiency?.average_calls_per_ticket ?? 0}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Token consumption · Last 30 days</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={dailyUsage}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis
                    tickFormatter={(value) =>
                      formatCompactNumber(Number(value))
                    }
                    tick={{ fontSize: 11 }}
                  />
                  <Tooltip
                    formatter={(value) => formatCompactNumber(Number(value))}
                  />
                  <Line
                    type="monotone"
                    dataKey="input_tokens"
                    name="Input"
                    stroke="#1973F4"
                    strokeWidth={2}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="output_tokens"
                    name="Output"
                    stroke="#16A34A"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Daily estimated cost · Last 30 days</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dailyUsage}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis
                    tickFormatter={(value) => `$${Number(value).toFixed(3)}`}
                    tick={{ fontSize: 11 }}
                  />
                  <Tooltip formatter={(value) => formatUsd(Number(value))} />
                  <Bar
                    dataKey="estimated_cost_usd"
                    name="Estimated cost"
                    fill="#1973F4"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Monthly token consumption</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={usage?.monthly ?? []}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis
                  tickFormatter={(value) => formatCompactNumber(Number(value))}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  formatter={(value) => formatCompactNumber(Number(value))}
                />
                <Bar
                  dataKey="total_tokens"
                  name="Tokens"
                  fill="#1973F4"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Latest ticket AI consumption</CardTitle>
          <Button asChild variant="outline" size="sm">
            <Link href="/admin/llm-usage">
              <ChartNoAxesCombined className="mr-2 size-4" />
              View all tickets
            </Link>
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          {recentTickets.length ? (
            recentTickets.map((ticket) => (
              <div
                key={ticket.ticket_id}
                className="flex flex-wrap items-center justify-between gap-3 border-b pb-3 last:border-0"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">
                    {ticket.subject}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {new Date(ticket.created_at).toLocaleDateString()} ·{" "}
                    {ticket.llm_calls} LLM calls
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-semibold">
                    {formatCompactNumber(ticket.total_tokens)} tokens
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {formatUsd(ticket.estimated_cost_usd)}
                  </p>
                </div>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">
              No ticket usage recorded in this period.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Account & security</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            <div>
              <h3 className="font-medium">Reset administrator password</h3>
              <p className="text-sm text-muted-foreground">
                Verify ownership through an email OTP. Your current password is
                not required.
              </p>
            </div>
            <Button variant="outline" onClick={handleRequestPasswordReset}>
              Send email verification code
            </Button>
            {passwordCodeRequested && (
              <div className="space-y-2">
                <Input
                  placeholder="6-digit email code"
                  inputMode="numeric"
                  maxLength={6}
                  value={passwordCode}
                  onChange={(event) =>
                    setPasswordCode(event.target.value.replace(/\D/g, ""))
                  }
                />
                <Input
                  type="password"
                  placeholder="New password (12+ characters)"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                />
                <Input
                  type="password"
                  placeholder="Confirm new password"
                  value={confirmNewPassword}
                  onChange={(event) =>
                    setConfirmNewPassword(event.target.value)
                  }
                />
                <Button
                  onClick={handleConfirmPasswordReset}
                  disabled={
                    passwordCode.length !== 6 ||
                    newPassword.length < 12 ||
                    newPassword !== confirmNewPassword
                  }
                >
                  Update password
                </Button>
              </div>
            )}
          </div>
          <div className="space-y-3">
            <div>
              <h3 className="font-medium">Replace authenticator</h3>
              <p className="text-sm text-muted-foreground">
                Your current authenticator remains active until the replacement
                is verified.
              </p>
            </div>
            <Button variant="outline" onClick={handleStartMfaReplacement}>
              Generate new authenticator QR
            </Button>
            {replacementQr && (
              <div className="space-y-2 rounded-lg border p-3">
                <img
                  src={replacementQr}
                  alt="New authenticator QR code"
                  className="size-44 rounded bg-white p-2"
                />
                <p className="break-all text-xs text-muted-foreground">
                  Manual key: {replacementSecret}
                </p>
                <Input
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="New 6-digit code"
                  value={replacementCode}
                  onChange={(event) =>
                    setReplacementCode(event.target.value.replace(/\D/g, ""))
                  }
                />
                <Button
                  disabled={replacementCode.length !== 6}
                  onClick={handleVerifyMfaReplacement}
                >
                  Verify and replace
                </Button>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent security incidents</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {incidents.length === 0 && (
            <p className="text-sm text-muted-foreground">
              No incidents recorded.
            </p>
          )}
          {incidents.map((incident) => (
            <div
              key={incident.id}
              className="flex flex-wrap items-start justify-between gap-3 border-b pb-3 last:border-0"
            >
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">
                    {incident.category.replaceAll("_", " ")}
                  </span>
                  <span className="rounded bg-muted px-2 py-0.5 text-xs">
                    {incident.severity}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {new Date(incident.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm text-muted-foreground">
                  {incident.reason}
                </p>
                {incident.excerpt && (
                  <p className="break-words text-xs text-muted-foreground">
                    {incident.excerpt}
                  </p>
                )}
              </div>
              <select
                aria-label="Incident status"
                className="h-9 rounded-md border bg-background px-2 text-sm"
                value={incident.status}
                onChange={(event) =>
                  void handleIncidentStatus(incident.id, event.target.value)
                }
              >
                <option value="new">New</option>
                <option value="reviewing">Reviewing</option>
                <option value="resolved">Resolved</option>
                <option value="false_positive">False positive</option>
              </select>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
