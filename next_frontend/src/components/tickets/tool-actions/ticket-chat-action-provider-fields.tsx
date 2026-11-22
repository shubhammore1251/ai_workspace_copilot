import { Loader2, Play, Search, Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  ActionSelect,
  inputClass,
  textareaClass,
} from "@/components/tickets/tool-actions/ticket-chat-action-form-primitives";
import type {
  TicketChatActionFieldsHandlers,
  TicketChatActionFieldsState,
} from "@/components/tickets/tool-actions/ticket-chat-action-fields.types";

type ProviderFieldsProps = {
  state: TicketChatActionFieldsState;
  handlers: TicketChatActionFieldsHandlers;
};

export function GmailActionFields({ state, handlers }: ProviderFieldsProps) {
  const {
    action, aiInstructions, to, cc, bcc, subject, body, count, filter,
    channel, channels, query, searchBy, priority, pipeline, status,
    metadataLoading, metadataError, targetTicket, note, drafts, selectedDraft,
    selectedDraftRecord, hubspotPipelines, draftOptions, selectedPipelineStages,
    priorityOptions, searchByOptions, busy, drafting,
  } = state;
  const {
    onAiInstructionsChange: handleAiInstructionsChange,
    onToChange: handleToChange,
    onCcChange: handleCcChange,
    onBccChange: handleBccChange,
    onSubjectChange: handleSubjectChange,
    onBodyChange: handleBodyChange,
    onDraftWithAI: draftWithAI,
    onExecute: execute,
    onSelectedDraftChange: setSelectedDraft,
    onCountSelection: handleCountSelection,
    onCountChange: setCount,
    onFilterChange: handleFilterChange,
    onSlackChannelSelection: handleSlackChannelSelection,
    onChannelChange: handleChannelChange,
    onSearchBySelection: handleSearchBySelection,
    onQueryChange: handleQueryChange,
    onPipelineSelection: handlePipelineSelection,
    onPriorityChange: setPriority,
    onStatusChange: setStatus,
    onTargetTicketChange: handleTargetTicketChange,
    onNoteChange: handleNoteChange,
  } = handlers;

  return (
    <>
        {action === "GMAIL_SEND_EMAIL" && (
          <>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              To
              <input
                className={inputClass}
                value={to}
                onChange={handleToChange}
                placeholder="name@example.com"
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Cc
                <input
                  className={inputClass}
                  value={cc}
                  onChange={handleCcChange}
                  placeholder="Optional"
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Bcc
                <input
                  className={inputClass}
                  value={bcc}
                  onChange={handleBccChange}
                  placeholder="Optional"
                />
              </label>
            </div>
            <input
              className={inputClass}
              value={subject}
              onChange={handleSubjectChange}
              placeholder="Subject"
            />
            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Write the email..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                {busy ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Send className="mr-2 h-4 w-4" />
                )}
                Send
              </Button>
            </div>
          </>
        )}
        {action === "GMAIL_SEND_DRAFT" && (
          <>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Draft
              <ActionSelect
                value={selectedDraft}
                onValueChange={setSelectedDraft}
                placeholder="Select a saved Gmail draft"
                options={draftOptions}
                disabled={metadataLoading || drafts.length === 0}
              />
            </label>
            {selectedDraftRecord && (
              <div className="grid gap-2 rounded-lg border border-border bg-muted/40 p-3 text-sm">
                <div className="font-medium text-foreground">
                  {String(selectedDraftRecord.subject || "Draft preview")}
                </div>
                <div className="text-xs text-muted-foreground">
                  {String(
                    selectedDraftRecord.to ||
                      selectedDraftRecord.recipient ||
                      "Recipients are stored in the selected draft",
                  )}
                </div>
                <p className="max-h-28 overflow-auto whitespace-pre-wrap text-sm text-muted-foreground">
                  {String(
                    selectedDraftRecord.body ||
                      selectedDraftRecord.snippet ||
                      "Select this draft to send its saved content.",
                  )}
                </p>
              </div>
            )}
            <Button
              type="button"
              onClick={execute}
              disabled={busy || !selectedDraft}
              className="h-10 rounded-xl px-5 font-semibold shadow-sm"
            >
              {busy ? "Sending…" : "Send draft"}
            </Button>
          </>
        )}
        {action === "GMAIL_FETCH_EMAILS" && (
          <>
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-muted-foreground">
                Most recent
              </span>
              {["3", "5", "10"].map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={handleCountSelection(v)}
                  className={`rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors ${count === v ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
                >
                  {v}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={filter}
              onChange={handleFilterChange}
              placeholder="Optional: subject contains..."
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              {busy ? "Fetching…" : "Fetch"}
            </Button>
          </>
        )}
    </>
  );
}

export function SlackActionFields({ state, handlers }: ProviderFieldsProps) {
  const {
    action, aiInstructions, to, cc, bcc, subject, body, count, filter,
    channel, channels, query, searchBy, priority, pipeline, status,
    metadataLoading, metadataError, targetTicket, note, drafts, selectedDraft,
    selectedDraftRecord, hubspotPipelines, draftOptions, selectedPipelineStages,
    priorityOptions, searchByOptions, busy, drafting,
  } = state;
  const {
    onAiInstructionsChange: handleAiInstructionsChange,
    onToChange: handleToChange,
    onCcChange: handleCcChange,
    onBccChange: handleBccChange,
    onSubjectChange: handleSubjectChange,
    onBodyChange: handleBodyChange,
    onDraftWithAI: draftWithAI,
    onExecute: execute,
    onSelectedDraftChange: setSelectedDraft,
    onCountSelection: handleCountSelection,
    onCountChange: setCount,
    onFilterChange: handleFilterChange,
    onSlackChannelSelection: handleSlackChannelSelection,
    onChannelChange: handleChannelChange,
    onSearchBySelection: handleSearchBySelection,
    onQueryChange: handleQueryChange,
    onPipelineSelection: handlePipelineSelection,
    onPriorityChange: setPriority,
    onStatusChange: setStatus,
    onTargetTicketChange: handleTargetTicketChange,
    onNoteChange: handleNoteChange,
  } = handlers;

  return (
    <>
        {action === "SLACK_LIST_CONVERSATIONS" && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-muted-foreground">
                Channels to fetch
              </span>
              {["3", "5", "10"].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={handleCountSelection(value)}
                  disabled={busy}
                  aria-pressed={count === value}
                  className={`rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${count === value ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
                >
                  {value}
                </button>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              Fetch only the selected number of channels from your Slack
              workspace.
            </p>
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              <Play className="mr-2 h-4 w-4" />
              {busy ? "Fetching…" : "Fetch channels"}
            </Button>
          </>
        )}
        {action === "SLACK_CHAT_POST_MESSAGE" && (
          <>
            <label className="grid gap-1 text-xs text-muted-foreground">
              Channel
              <ActionSelect
                value={channel}
                onValueChange={handleSlackChannelSelection}
                placeholder="Choose a Slack channel"
                options={channels.flatMap((item) => {
                  const value = item.id || item.name || "";
                  return value
                    ? [{ value, label: `#${item.name || value}` }]
                    : [];
                })}
                disabled={metadataLoading || channels.length === 0}
              />
              {channels.length === 0 && (
                <span className="text-xs text-muted-foreground">
                  {metadataLoading
                    ? "Loading channels…"
                    : "No channels were returned. Check Slack channel permissions."}
                </span>
              )}
            </label>
            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Write your message..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                Post
              </Button>
            </div>
          </>
        )}
        {action === "SLACK_FETCH_CONVERSATION_HISTORY" && (
          <>
            <input
              className={inputClass}
              value={channel}
              onChange={handleChannelChange}
              placeholder="Channel ID"
            />
            <ActionSelect
              value={count}
              onValueChange={setCount}
              placeholder="Message count"
              options={[
                { value: "3", label: "3 messages" },
                { value: "5", label: "5 messages" },
                { value: "10", label: "10 messages" },
              ]}
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              Fetch messages
            </Button>
          </>
        )}
    </>
  );
}

export function HubSpotActionFields({ state, handlers }: ProviderFieldsProps) {
  const {
    action, aiInstructions, to, cc, bcc, subject, body, count, filter,
    channel, channels, query, searchBy, priority, pipeline, status,
    metadataLoading, metadataError, targetTicket, note, drafts, selectedDraft,
    selectedDraftRecord, hubspotPipelines, draftOptions, selectedPipelineStages,
    priorityOptions, searchByOptions, busy, drafting,
  } = state;
  const {
    onAiInstructionsChange: handleAiInstructionsChange,
    onToChange: handleToChange,
    onCcChange: handleCcChange,
    onBccChange: handleBccChange,
    onSubjectChange: handleSubjectChange,
    onBodyChange: handleBodyChange,
    onDraftWithAI: draftWithAI,
    onExecute: execute,
    onSelectedDraftChange: setSelectedDraft,
    onCountSelection: handleCountSelection,
    onCountChange: setCount,
    onFilterChange: handleFilterChange,
    onSlackChannelSelection: handleSlackChannelSelection,
    onChannelChange: handleChannelChange,
    onSearchBySelection: handleSearchBySelection,
    onQueryChange: handleQueryChange,
    onPipelineSelection: handlePipelineSelection,
    onPriorityChange: setPriority,
    onStatusChange: setStatus,
    onTargetTicketChange: handleTargetTicketChange,
    onNoteChange: handleNoteChange,
  } = handlers;

  return (
    <>
        {(action === "HUBSPOT_SEARCH_TICKETS" ||
          action === "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA") && (
          <>
            <div className="flex flex-wrap gap-2">
              {searchByOptions.map(([v, label]) => (
                <button
                  key={v}
                  type="button"
                  onClick={handleSearchBySelection(v)}
                  className={`rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${searchBy === v ? "border-primary bg-primary text-primary-foreground shadow-sm" : "border-border/70 bg-muted/50 text-muted-foreground hover:bg-muted"}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={query}
              onChange={handleQueryChange}
              placeholder={
                searchBy === "contact_email" || searchBy === "email"
                  ? "contact@example.com"
                  : "Search..."
              }
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              <Search className="mr-2 h-4 w-4" />
              Search
            </Button>
          </>
        )}
        {action === "HUBSPOT_CREATE_TICKET" && (
          <>
            <input
              className={inputClass}
              value={subject}
              onChange={handleSubjectChange}
              placeholder="Ticket subject"
            />
            {metadataLoading && (
              <p className="text-xs text-muted-foreground">
                Loading options from HubSpot…
              </p>
            )}
            {metadataError && (
              <p
                role="alert"
                className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-200"
              >
                {metadataError}
              </p>
            )}
            {hubspotPipelines?.length > 0 && (
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Pipeline
                <ActionSelect
                  value={pipeline}
                  onValueChange={handlePipelineSelection}
                  placeholder="Select pipeline"
                  options={hubspotPipelines.map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={metadataLoading || hubspotPipelines.length === 0}
                />
              </label>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Priority
                <ActionSelect
                  value={priority}
                  onValueChange={setPriority}
                  placeholder="Select priority"
                  options={priorityOptions.map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={
                    metadataLoading ||
                    priorityOptions.length === 0
                  }
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Status
                <ActionSelect
                  value={status}
                  onValueChange={setStatus}
                  placeholder="Select status"
                  options={selectedPipelineStages.map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={metadataLoading || selectedPipelineStages.length === 0}
                />
              </label>
            </div>

            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Description"
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                Create
              </Button>
            </div>
          </>
        )}
        {(action === "HUBSPOT_UPDATE_TICKET" ||
          action === "HUBSPOT_CREATE_NOTE") && (
          <>
            <input
              className={inputClass}
              value={targetTicket}
              onChange={handleTargetTicketChange}
              placeholder="HubSpot ticket ID"
            />
            {action === "HUBSPOT_UPDATE_TICKET" ? (
              <>
                <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                  Pipeline
                  <ActionSelect
                    value={pipeline}
                    onValueChange={handlePipelineSelection}
                    placeholder="Select pipeline"
                    options={hubspotPipelines.map((option) => ({
                      value: option.value,
                      label: option.label,
                    }))}
                    disabled={metadataLoading || hubspotPipelines.length === 0}
                  />
                </label>
                <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                  Status
                  <ActionSelect
                    value={status}
                    onValueChange={setStatus}
                    placeholder="Select status"
                    options={selectedPipelineStages.map((option) => ({
                      value: option.value,
                      label: option.label,
                    }))}
                    disabled={
                      metadataLoading ||
                      selectedPipelineStages.length === 0
                    }
                  />
                </label>
              </>
            ) : (
              <>
                <Textarea
                  className={textareaClass}
                  value={note}
                  onChange={handleNoteChange}
                  placeholder="Internal note content"
                />
                <div className="flex items-center justify-between gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                    onClick={draftWithAI}
                    disabled={drafting}
                  >
                    <Sparkles className="mr-2 h-4 w-4" />
                    {drafting ? "Drafting…" : "Draft with AI"}
                  </Button>
                  <Button
                    type="button"
                    onClick={execute}
                    disabled={busy}
                  >
                    Add note
                  </Button>
                </div>
              </>
            )}
            {action === "HUBSPOT_UPDATE_TICKET" && (
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
              >
                Update
              </Button>
            )}
          </>
        )}
    </>
  );
}

