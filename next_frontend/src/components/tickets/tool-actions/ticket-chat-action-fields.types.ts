import type { ChangeEvent } from "react";
import type {
  ActionSelectOption,
  Channel,
  HubSpotPipeline,
} from "@/components/tickets/tool-actions/ticket-chat-action-form-primitives";

type DraftRecord = Record<string, unknown>;
type HubSpotField = {
  label: string;
  options: Array<{ label: string; value: string }>;
};

export type TicketChatActionFieldsState = {
  action: string;
  aiInstructions: string;
  to: string;
  cc: string;
  bcc: string;
  subject: string;
  body: string;
  count: string;
  filter: string;
  channel: string;
  channels: Channel[];
  query: string;
  searchBy: string;
  priority: string;
  pipeline: string;
  status: string;
  metadataLoading: boolean;
  metadataError: string;
  targetTicket: string;
  note: string;
  drafts: DraftRecord[];
  selectedDraft: string;
  selectedDraftRecord: DraftRecord | undefined;
  hubspotFields: Record<string, HubSpotField>;
  hubspotPipelines: HubSpotPipeline[];
  draftOptions: ActionSelectOption[];
  selectedPipelineStages: HubSpotPipeline["stages"];
  priorityOptions: HubSpotField["options"];
  searchByOptions: Array<[string, string]>;
  busy: boolean;
  drafting: boolean;
};

export type TicketChatActionFieldsHandlers = {
  onAiInstructionsChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onToChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onCcChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onBccChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onSubjectChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onBodyChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => void;
  onDraftWithAI: () => void;
  onExecute: () => void;
  onSelectedDraftChange: (value: string) => void;
  onCountSelection: (value: string) => () => void;
  onCountChange: (value: string) => void;
  onFilterChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onSlackChannelSelection: (value: string) => void;
  onChannelChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onSearchBySelection: (value: string) => () => void;
  onQueryChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onPipelineSelection: (value: string) => void;
  onPriorityChange: (value: string) => void;
  onStatusChange: (value: string) => void;
  onTargetTicketChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onNoteChange: (event: ChangeEvent<HTMLTextAreaElement>) => void;
};

export type TicketChatActionFieldsProps = {
  state: TicketChatActionFieldsState;
  handlers: TicketChatActionFieldsHandlers;
};

