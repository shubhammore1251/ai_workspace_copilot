import { Suspense } from "react";
import TicketDetailClient from "./ticket-detail-client";

export const instant = false;

export default function TicketDetailPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-[60vh] items-center justify-center">
          <p className="text-sm text-muted-foreground">
            Loading ticket...
          </p>
        </main>
      }
    >
      <TicketDetailClient />
    </Suspense>
  );
}