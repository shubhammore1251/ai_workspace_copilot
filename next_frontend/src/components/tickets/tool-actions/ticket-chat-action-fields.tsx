"use client";

import {
  GmailActionFields,
  HubSpotActionFields,
  SlackActionFields,
} from "@/components/tickets/tool-actions/ticket-chat-action-provider-fields";
import { inputClass } from "@/components/tickets/tool-actions/ticket-chat-action-form-primitives";
import type { TicketChatActionFieldsProps } from "@/components/tickets/tool-actions/ticket-chat-action-fields.types";

const ACTIONS_WITH_AI_DRAFTING = new Set([
  "GMAIL_SEND_EMAIL",
  "SLACK_CHAT_POST_MESSAGE",
  "HUBSPOT_CREATE_TICKET",
  "HUBSPOT_CREATE_NOTE",
]);

export function TicketChatActionFields({
  state,
  handlers,
}: TicketChatActionFieldsProps) {
  const { action, aiInstructions } = state;
  const handleAiInstructionsChange = handlers.onAiInstructionsChange;

  return (
    <div className="grid min-w-0 gap-3.5">
      {ACTIONS_WITH_AI_DRAFTING.has(action) && (
        <input
          className={inputClass}
          value={aiInstructions}
          onChange={handleAiInstructionsChange}
          placeholder="Optional extra instructions for AI (tone, details...)"
        />
      )}
      <GmailActionFields state={state} handlers={handlers} />
      <SlackActionFields state={state} handlers={handlers} />
      <HubSpotActionFields state={state} handlers={handlers} />
    </div>
  );
}
