import { apiGet, apiPatch, apiPost } from "../request";
import { API_URLS } from "../urls";
import type { ChatMessage } from "./chat";

export interface PendingAction {
  id: string;
  conversation_id: string | null;
  origin_message_id?: string | null;
  ticket_conversation_id?: string | null;
  ticket_origin_message_id?: string | null;
  connector_connection_id: string;
  provider: string;
  tool_name: string;
  operation_type: string;
  summary: string;
  arguments: Record<string, unknown>;
  arguments_sha256: string;
  status:
    | "pending_approval"
    | "approved"
    | "denied"
    | "executing"
    | "executed"
    | "failed"
    | "expired";
  requested_at: string;
  expires_at: string;
  approved_at?: string | null;
  denied_at?: string | null;
  executed_at?: string | null;
  result?: Record<string, unknown> | null;
  error_code?: string | null;
}

export interface PendingActionDecision {
  action: PendingAction;
  message: string;
  assistant_message: ChatMessage | null;
}

export const pendingActionsApi = {
  list: (
    params: {
      status?: string;
      limit?: number;
      ticket_conversation_id?: string;
    } = {},
  ) => apiGet<PendingAction[]>(API_URLS.pendingActions.list, { params }),
  approve: (actionId: string, expectedArgumentsSha256: string) =>
    apiPost<PendingActionDecision>(
      API_URLS.pendingActions.approve(actionId),
      { expected_arguments_sha256: expectedArgumentsSha256 },
    ),
  revise: (
    actionId: string,
    expectedArgumentsSha256: string,
    arguments_: Record<string, unknown>,
  ) =>
    apiPatch<PendingAction>(
      API_URLS.pendingActions.revise(actionId),
      {
        expected_arguments_sha256: expectedArgumentsSha256,
        arguments: arguments_,
      },
    ),
  deny: (actionId: string) =>
    apiPost<PendingActionDecision>(API_URLS.pendingActions.deny(actionId)),
};
