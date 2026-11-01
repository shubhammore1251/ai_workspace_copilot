import { create } from "zustand";
import { ticketsApi, type TicketSummary } from "@/lib/api/services/tickets";

export interface TicketCounts {
  total: number;
  open: number;
  awaitingReview: number;
  escalated: number;
  inboxBadge: number;
  byStatus: Record<string, number>;
}

interface TicketStore extends TicketCounts {
  isLoading: boolean;
  lastFetchedAt: number | null;
  error: string | null;
  refreshTicketCounts: (force?: boolean) => Promise<void>;
  resetTicketCounts: () => void;
}

const initialCounts: TicketCounts = {
  total: 0,
  open: 0,
  awaitingReview: 0,
  escalated: 0,
  inboxBadge: 0,
  byStatus: {},
};

let refreshPromise: Promise<void> | null = null;

export const useTicketStore = create<TicketStore>((set, get) => ({
  ...initialCounts,
  isLoading: false,
  lastFetchedAt: null,
  error: null,
  refreshTicketCounts: async (force = false) => {
    const { lastFetchedAt } = get();
    if (!force && lastFetchedAt && Date.now() - lastFetchedAt < 5_000) return;
    if (refreshPromise) return refreshPromise;

    set({ isLoading: true, error: null });
    const currentRefresh = (async () => {
      try {
        const summary: TicketSummary = await ticketsApi.summary();
        set({
          total: summary.total,
          open: summary.open,
          awaitingReview: summary.awaiting_review,
          escalated: summary.escalated,
          inboxBadge: summary.inbox_badge,
          byStatus: summary.by_status ?? {},
          lastFetchedAt: Date.now(),
          isLoading: false,
          error: null,
        });
      } catch (error) {
        set({
          isLoading: false,
          error: error instanceof Error ? error.message : "Unable to load ticket counts.",
        });
      } finally {
        refreshPromise = null;
      }
    })();
    refreshPromise = currentRefresh;

    return currentRefresh;
  },
  resetTicketCounts: () => {
    refreshPromise = null;
    set({ ...initialCounts, isLoading: false, lastFetchedAt: null, error: null });
  },
}));
