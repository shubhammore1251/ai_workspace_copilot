"use client";

import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useRouter } from "next/navigation";
import type { KeyboardEvent } from "react";
import type { Ticket } from "@/lib/mock-data";
import { PriorityBadge, StatusBadge } from "./primitives";

interface TicketTableProps {
  tickets: Ticket[];
  compact?: boolean;
  onDelete?: (ticketId: string) => void;
  onRunAI?: (ticketId: string) => void;
}

export function TicketTable({
  tickets,
  compact = false,
  onDelete,
  onRunAI,
}: TicketTableProps) {
  const router = useRouter();

  const navigateToTicket = (ticketId: string) => {
    router.push(`/inbox/${encodeURIComponent(ticketId)}`);
  };
  const handleTicketClick = (ticketId: string) => () =>
    navigateToTicket(ticketId);
  const handleTicketKeyDown =
    (ticketId: string) => (event: KeyboardEvent<HTMLTableRowElement>) => {
      if (event.key === "Enter") navigateToTicket(ticketId);
    };

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] text-sm">
        <thead>
          <tr className="bg-surface text-left text-xs font-medium text-muted-foreground">
            <th className="rounded-l-lg px-3 py-2.5 font-medium">
              {compact ? "Customer" : "Subject"}
            </th>
            <th className="px-3 py-2.5 font-medium">
              {compact ? "Subject" : "Customer"}
            </th>
            <th className="px-3 py-2.5 font-medium">Category</th>
            <th className="px-3 py-2.5 font-medium">Priority</th>
            <th className="px-3 py-2.5 font-medium">Status</th>
            <th className="px-3 py-2.5 font-medium">Source</th>
            <th className="rounded-r-lg px-3 py-2.5 font-medium">Received</th>
            {onDelete && <th className="px-3 py-2.5 font-medium">Actions</th>}
          </tr>
        </thead>

        <tbody className="divide-y">
          {tickets.map((ticket) => {
            const subject = (
              <div className="min-w-0">
                <p className="truncate font-medium">{ticket.subject}</p>
                {!compact && (
                  <p className="text-xs text-muted-foreground">{ticket.id}</p>
                )}
              </div>
            );

            const customer = (
              <div>
                <p className={compact ? "font-medium" : ""}>
                  {ticket.customer}
                </p>
                {!compact && (
                  <p className="text-xs text-muted-foreground">
                    {ticket.company}
                  </p>
                )}
              </div>
            );

            return (
              <tr
                key={ticket.id}
                tabIndex={0}
                onClick={handleTicketClick(ticket.id)}
                onKeyDown={handleTicketKeyDown(ticket.id)}
                className="cursor-pointer transition-colors hover:bg-muted/60 focus-visible:bg-muted/60"
              >
                <td className="max-w-[280px] px-3 py-3">
                  {compact ? customer : subject}
                </td>
                <td className="max-w-[260px] px-3 py-3">
                  {compact ? (
                    <span className="truncate">{ticket.subject}</span>
                  ) : (
                    customer
                  )}
                </td>
                <td className="px-3 py-3 text-muted-foreground">
                  {ticket.category}
                </td>
                <td className="px-3 py-3">
                  <PriorityBadge priority={ticket.priority} />
                </td>
                <td className="px-3 py-3">
                  <StatusBadge status={ticket.status} />
                </td>
                <td className="px-3 py-3 text-muted-foreground">
                  {ticket.source}
                </td>
                <td className="whitespace-nowrap px-3 py-3 text-muted-foreground">
                  {ticket.received}
                </td>
                {onDelete && (
                  // Keep button clicks from also opening the ticket.
                  <td
                    className="whitespace-nowrap px-3 py-3"
                    onClick={(event) => event.stopPropagation()}
                    onKeyDown={(event) => event.stopPropagation()}
                  >
                    {ticket.status === "Spam" && onRunAI && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="mr-1"
                        onClick={() => onRunAI(ticket.id)}
                      >
                        Not spam
                      </Button>
                    )}
                    <Button
                      size="icon"
                      variant="ghost"
                      className="text-destructive"
                      aria-label={`Delete ticket ${ticket.subject}`}
                      onClick={() => onDelete(ticket.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
