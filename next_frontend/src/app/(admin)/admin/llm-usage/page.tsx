"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ArrowLeft,
  Loader2,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";

import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import {
  adminApi,
  type AdminUsageTicket,
  type AdminUsageCall,
  type AdminUsageOperationSummary,
} from "@/lib/api/services/admin";
import { formatCompactNumber, formatUsd } from "@/lib/format-metrics";

type FeatureBreakdown = Awaited<
  ReturnType<typeof adminApi.usageTicketDetail>
>["feature_breakdown"];

type ExecutionGroup = {
  id: string;
  calls: AdminUsageCall[];
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  totalCost: number;
};

function groupCallsByExecution(calls: AdminUsageCall[]): ExecutionGroup[] {
  const groups = new Map<string, ExecutionGroup>();

  calls.forEach((call) => {
    const id = call.execution_id || `unlinked-${call.id}`;

    let group = groups.get(id);

    if (!group) {
      group = {
        id,
        calls: [],
        inputTokens: 0,
        outputTokens: 0,
        totalTokens: 0,
        totalCost: 0,
      };

      groups.set(id, group);
    }

    group.calls.push(call);
    group.inputTokens += call.input_tokens ?? 0;
    group.outputTokens += call.output_tokens ?? 0;
    group.totalTokens += call.total_tokens ?? 0;
    group.totalCost += call.estimated_cost_usd ?? 0;
  });

  return Array.from(groups.values()).sort((a, b) => {
    const firstDate = new Date(a.calls[0].created_at).getTime();
    const secondDate = new Date(b.calls[0].created_at).getTime();

    return secondDate - firstDate;
  });
}

export default function AdminLlmUsagePage() {
  const { session, isLoading } = useWorkspaceSession();

  const [items, setItems] = useState<AdminUsageTicket[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);

  const [selected, setSelected] = useState<AdminUsageTicket | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [calls, setCalls] = useState<AdminUsageCall[]>([]);
  const [operationBreakdown, setOperationBreakdown] = useState<
    AdminUsageOperationSummary[]
  >([]);
  const [featureBreakdown, setFeatureBreakdown] = useState<FeatureBreakdown>(
    [],
  );

  const executionGroups = useMemo(() => groupCallsByExecution(calls), [calls]);

  const loadTickets = useCallback(async () => {
    setLoading(true);

    try {
      const result = await adminApi.usageTickets({
        page,
        page_size: 25,
        search: search || undefined,
      });

      setItems(Array.isArray(result?.items) ? result.items : []);
      setTotal(Number.isFinite(result?.total) ? result.total : 0);
      setPages(Number.isFinite(result?.pages) ? Math.max(1, result.pages) : 1);
    } catch {
      toast.error("Unable to load ticket usage.");
    } finally {
      setLoading(false);
    }
  }, [page, search]);

  useEffect(() => {
    if (!isLoading && session?.user.role === "admin") {
      void loadTickets();
    }
  }, [isLoading, session, loadTickets]);

  const openTicket = async (ticket: AdminUsageTicket) => {
    setSelected(ticket);
    setDetailLoading(true);
    setCalls([]);
    setOperationBreakdown([]);
    setFeatureBreakdown([]);

    try {
      const detail = await adminApi.usageTicketDetail(ticket.ticket_id);

      setCalls(detail.calls ?? []);
      setFeatureBreakdown(detail.feature_breakdown ?? []);
      setOperationBreakdown(detail.operation_breakdown ?? []);
    } catch {
      toast.error("Unable to load ticket executions.");
    } finally {
      setDetailLoading(false);
    }
  };

  const closeDetails = () => {
    setSelected(null);
    setCalls([]);
    setFeatureBreakdown([]);
    setOperationBreakdown([]);
  };

  if (isLoading || !session || session.user.role !== "admin") {
    return null;
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Link
          href="/admin"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="size-4" />
          Admin overview
        </Link>

        <h1 className="text-2xl font-semibold">LLM usage by ticket</h1>

        <p className="text-sm text-muted-foreground">
          All tickets, their cumulative model usage, and individual LLM
          executions.
        </p>
      </div>

      <Card className="min-w-0">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-4">
          <CardTitle className="text-base">
            Ticket consumption
            <span className="ml-2 text-sm font-normal text-muted-foreground">
              {total.toLocaleString()} tickets
            </span>
          </CardTitle>

          <div className="relative w-full max-w-xs">
            <Search className="absolute left-3 top-2.5 size-4 text-muted-foreground" />
            <Input
              className="pl-9"
              placeholder="Search subject or ticket ID"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </div>
        </CardHeader>

        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Ticket</TableHead>
                <TableHead>Date</TableHead>
                <TableHead>Calls</TableHead>
                <TableHead>Input</TableHead>
                <TableHead>Output</TableHead>
                <TableHead>Total</TableHead>
                <TableHead>Cost</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>

            <TableBody>
              {items.map((item) => (
                <TableRow key={item.ticket_id}>
                  <TableCell className="max-w-[260px]">
                    <div className="truncate font-medium">{item.subject}</div>
                    <div className="text-xs text-muted-foreground">
                      {item.ticket_id.slice(0, 8)}
                    </div>
                  </TableCell>

                  <TableCell>
                    {new Date(item.created_at).toLocaleDateString()}
                  </TableCell>

                  <TableCell>{item.llm_calls}</TableCell>
                  <TableCell>
                    {formatCompactNumber(item.input_tokens)}
                  </TableCell>
                  <TableCell>
                    {formatCompactNumber(item.output_tokens)}
                  </TableCell>
                  <TableCell className="font-medium">
                    {formatCompactNumber(item.total_tokens)}
                  </TableCell>

                  <TableCell>
                    {item.estimated_cost_usd == null
                      ? item.llm_calls > 0
                        ? "Unpriced"
                        : "—"
                      : formatUsd(item.estimated_cost_usd)}

                    {item.unpriced_calls > 0 && (
                      <span className="block text-xs text-muted-foreground">
                        {item.unpriced_calls} unpriced calls
                      </span>
                    )}
                  </TableCell>

                  <TableCell>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void openTicket(item)}
                    >
                      Details
                    </Button>
                  </TableCell>
                </TableRow>
              ))}

              {!items.length && (
                <TableRow>
                  <TableCell
                    colSpan={8}
                    className="py-8 text-center text-muted-foreground"
                  >
                    {loading ? "Loading…" : "No tickets found for this period."}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>

          <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
            <span>
              Page {page} of {pages}
            </span>

            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={page <= 1 || loading}
                onClick={() => setPage((value) => value - 1)}
              >
                <ChevronLeft className="size-4" />
                Previous
              </Button>

              <Button
                size="sm"
                variant="outline"
                disabled={page >= pages || loading}
                onClick={() => setPage((value) => value + 1)}
              >
                Next
                <ChevronRight className="size-4" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <Dialog
        open={selected !== null}
        onOpenChange={(open) => {
          if (!open) closeDetails();
        }}
      >
        <DialogContent className="!left-1/2 !top-1/2 !w-[calc(100vw-32px)] !max-w-none !-translate-x-1/2 !-translate-y-1/2 max-h-[90dvh] overflow-x-hidden overflow-y-auto p-6 sm:!max-w-none lg:!w-[min(1100px,calc(100vw-64px))]">
          <DialogHeader>
            <DialogTitle>Ticket LLM usage details</DialogTitle>
            <DialogDescription>
              {selected?.subject}
              {selected && (
                <span className="mt-1 block text-xs">
                  Ticket ID: {selected.ticket_id}
                </span>
              )}
            </DialogDescription>
          </DialogHeader>

          {detailLoading ? (
            <div className="flex min-h-64 flex-col items-center justify-center gap-3">
              <Loader2 className="size-8 animate-spin text-primary" />
              <p className="text-sm text-muted-foreground">
                Loading LLM execution details…
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric
                  label="Total calls"
                  value={Number(selected?.llm_calls ?? 0).toLocaleString()}
                />
                <Metric
                  label="Input tokens"
                  value={formatCompactNumber(selected?.input_tokens ?? 0)}
                />
                <Metric
                  label="Output tokens"
                  value={formatCompactNumber(selected?.output_tokens ?? 0)}
                />
                <Metric
                  label="Estimated cost"
                  value={formatUsd(selected?.estimated_cost_usd ?? null)}
                />
              </div>

              {operationBreakdown.length > 0 && (
                <section className="space-y-3">
                  <div>
                    <h3 className="text-sm font-semibold">
                      LLM usage by operation
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      Individual model operations and their consumption.
                    </p>
                  </div>

                  <div className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                    {operationBreakdown.map((operation) => (
                      <div
                        key={`${operation.raw_operation}:${operation.operation}`}
                        className="min-w-0 rounded-lg border p-3"
                      >
                        <p className="text-sm font-medium">
                          {operation.operation}
                        </p>
                        <p className="mt-1 text-lg font-semibold">
                          {operation.calls.toLocaleString()} calls
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {formatCompactNumber(operation.total_tokens)} tokens ·{" "}
                          {formatUsd(operation.estimated_cost_usd)}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          Input {formatCompactNumber(operation.input_tokens)} ·
                          Output {formatCompactNumber(operation.output_tokens)}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {featureBreakdown.length > 0 && (
                <section className="space-y-3">
                  <h3 className="text-sm font-semibold">Usage by workflow</h3>

                  <div className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                    {featureBreakdown.map((feature) => (
                      <div
                        key={feature.feature}
                        className="min-w-0 rounded-lg border p-3"
                      >
                        <p className="text-sm font-medium">{feature.feature}</p>
                        <p className="mt-1 text-lg font-semibold">
                          {feature.calls.toLocaleString()} calls
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {formatCompactNumber(feature.total_tokens)} tokens ·{" "}
                          {formatUsd(feature.estimated_cost_usd)}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          Input {formatCompactNumber(feature.input_tokens)} ·
                          Output {formatCompactNumber(feature.output_tokens)}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <section className="space-y-3">
                <div>
                  <h3 className="text-sm font-semibold">
                    Chat executions ({executionGroups.length})
                  </h3>
                  <p className="text-xs text-muted-foreground">
                    Expand an execution to inspect its individual LLM
                    operations.
                  </p>
                </div>

                {executionGroups.length > 0 ? (
                  <div className="space-y-3">
                    {executionGroups.map((group, index) => (
                      <details
                        key={group.id}
                        className="group rounded-lg border"
                      >
                        <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 p-4 [&::-webkit-details-marker]:hidden">
                          <div className="min-w-0">
                            <p className="font-medium">Execution {index + 1}</p>
                            <p className="text-xs text-muted-foreground">
                              {group.calls.length} LLM calls ·{" "}
                              {new Date(
                                group.calls[0].created_at,
                              ).toLocaleString()}
                            </p>
                          </div>

                          <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
                            <span>
                              {formatCompactNumber(group.totalTokens)} tokens
                            </span>
                            <span>{formatUsd(group.totalCost)}</span>
                            <span className="font-medium text-foreground">
                              View details ↓
                            </span>
                          </div>
                        </summary>

                        <div className="space-y-3 border-t p-4">
                          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                            <Metric
                              label="Calls"
                              value={String(group.calls.length)}
                            />
                            <Metric
                              label="Input"
                              value={formatCompactNumber(group.inputTokens)}
                            />
                            <Metric
                              label="Output"
                              value={formatCompactNumber(group.outputTokens)}
                            />
                            <Metric
                              label="Total cost"
                              value={formatUsd(group.totalCost)}
                            />
                          </div>

                          {group.calls.map((call) => (
                            <div
                              key={call.id}
                              className="min-w-0 rounded-lg bg-muted/30 p-3"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <p className="text-sm font-medium">
                                  {call.operation_label ?? call.operation}
                                </p>
                                <span className="text-xs text-muted-foreground">
                                  {call.provider} · {call.model}
                                </span>
                              </div>

                              <p className="mt-1 text-xs text-muted-foreground">
                                {call.workflow} / {call.agent_name} ·{" "}
                                {call.status}
                              </p>

                              <p className="mt-1 text-xs text-muted-foreground">
                                {new Date(call.created_at).toLocaleString()} ·{" "}
                                {call.latency_ms == null
                                  ? "Latency unavailable"
                                  : `${call.latency_ms} ms`}
                              </p>

                              <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                                <Metric
                                  label="Input"
                                  value={formatCompactNumber(
                                    call.input_tokens ?? 0,
                                  )}
                                />
                                <Metric
                                  label="Output"
                                  value={formatCompactNumber(
                                    call.output_tokens ?? 0,
                                  )}
                                />
                                <Metric
                                  label="Total"
                                  value={formatCompactNumber(
                                    call.total_tokens ?? 0,
                                  )}
                                />
                                <Metric
                                  label="Cost"
                                  value={formatUsd(call.estimated_cost_usd)}
                                />
                              </div>

                              {call.prompt_components && (
                                <div className="mt-3 border-t pt-3">
                                  <p className="mb-2 text-sm font-medium">
                                    Prompt component breakdown{" "}
                                    {call.prompt_components._estimated
                                      ? "(estimated)"
                                      : "(approximate breakdown)"}
                                  </p>

                                  <div className="flex flex-wrap gap-2">
                                    {Object.entries(call.prompt_components)
                                      .filter(
                                        ([key]) =>
                                          key !== "_estimated" &&
                                          key !== "_approximate",
                                      )
                                      .map(([key, value]) => (
                                        <span
                                          key={key}
                                          className="rounded-md bg-muted px-2 py-1 text-xs"
                                        >
                                          {key.replaceAll("_", " ")}:{" "}
                                          {formatCompactNumber(Number(value))}{" "}
                                          tokens
                                        </span>
                                      ))}
                                  </div>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </details>
                    ))}
                  </div>
                ) : (
                  <p className="rounded-lg border py-8 text-center text-sm text-muted-foreground">
                    No LLM calls are linked to this ticket.
                  </p>
                )}
              </section>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-lg border p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 break-words text-lg font-semibold">{value}</p>
    </div>
  );
}
