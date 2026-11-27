// src/app/(workspace)/inbox/[ticketId]/page.tsx
import type { Metadata } from "next";
import { Suspense } from "react";
import TicketDetailClient from "./ticket-detail-client";
import { TicketDetailSkeleton } from "@/components/shared/page-skeletons";

export const metadata: Metadata = {
  title: "Ticket details",
  description:
    "Review ticket context, AI triage, suggested responses, and support activity.",
};

export default function TicketDetailPage() {
  return (
    <Suspense fallback={<TicketDetailSkeleton />}>
      <TicketDetailClient />
    </Suspense>
  );
}
