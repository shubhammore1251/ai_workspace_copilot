"use client";

import { useRouter } from "next/navigation";
import type { KeyboardEvent } from "react";
import type { Ticket } from "@/lib/mock-data";
import { PriorityBadge, StatusBadge } from "./primitives";

interface TicketTableProps {
  tickets: Ticket[];
  compact?: boolean;
}

export function TicketTable({ tickets, compact = false }: TicketTableProps) {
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
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
