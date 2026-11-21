"use client";

import { ExternalLink, Eye } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TicketToolCard } from "@/components/tickets/tool-actions/ticket-tool-card";
import {
  actionProviderLabel,
  actionResultStatus,
  friendlyActionLabel,
} from "@/components/tickets/ticket-chat-utils";
import {
  createEmailSummary,
  emailBodyText,
  emailSummary,
  hubSpotDisplayDate,
  hubSpotRecordProperties,
  hubSpotText,
  slackChannelSummary,
  slackMessageSummary,
  slackMessageText,
  structuredResultRows,
} from "@/components/tickets/ticket-chat-result-utils";
import type { TicketConversationMessage } from "@/lib/api/services/tickets";

export type SelectedToolRecord = {
  subject: string;
  sender: string;
  date: string;
  summary: string;
  url: string;
  kind?: "email" | "slack";
};

type Props = {
  message: TicketConversationMessage;
  onSelectRecord: (record: SelectedToolRecord) => void;
};

/** Renders structured results returned by connected provider actions. */
export function TicketStructuredActionResult({
  message,
  onSelectRecord,
}: Props) {
  const toolSelection = message.tool_selection;
  const rows = structuredResultRows(toolSelection?.result);
  const actionName = String(toolSelection?.action_name || "").toUpperCase();
  const isReadAction = /FETCH|SEARCH|LIST|GET|READ/.test(actionName);
  const firstResult = rows[0];
  const preview = firstResult
    ? String(
        firstResult.subject ||
          firstResult.name ||
          firstResult.title ||
          firstResult.text ||
          firstResult.body ||
          "Results are ready to review.",
      ).slice(0, 150)
    : "No matching records were returned.";

  // Provider-specific data shaping stays outside the JSX tree.
  const renderResultContent = () => {
    if (actionName === "SLACK_LIST_CONVERSATIONS") {
      return (
        <div className="space-y-3">
          <div>
            <p className="text-xs font-semibold">
              Channels
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              {rows.length}{" "}
              {rows.length === 1
                ? "channel"
                : "channels"}{" "}
              fetched
            </p>
          </div>
          {rows.length ? (
            <div className="space-y-2">
              {rows.map((row, index) => {
                const name = String(
                  row.name ||
                    row.channel_name ||
                    row.display_name ||
                    `Channel ${index + 1}`,
                );
                const members =
                  row.num_members ??
                  row.member_count ??
                  row.members_count;
                return (
                  <article
                    key={String(
                      row.id || row.channel_id || name,
                    )}
                    className="rounded-lg border border-border bg-card px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-sm font-semibold">
                        #{name.replace(/^#/, "")}
                      </p>
                      {members != null && (
                        <span className="shrink-0 text-[10px] text-muted-foreground">
                          {String(members)} members
                        </span>
                      )}
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted-foreground">
                      {slackChannelSummary(row)}
                    </p>
                  </article>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              No Slack channels were returned.
            </p>
          )}
        </div>
      );
    }
    const isHubSpotTicketSearch =
      actionName === "HUBSPOT_SEARCH_TICKETS";
    const isHubSpotContactSearch =
      actionName ===
      "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA";
    if (
      isHubSpotTicketSearch ||
      isHubSpotContactSearch
    ) {
      return rows.length ? (
        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold">
              {isHubSpotTicketSearch
                ? "Matching tickets"
                : "Matching contacts"}
            </p>
            <span className="text-[11px] text-muted-foreground">
              {rows.length} found
            </span>
          </div>
          {rows.slice(0, 10).map((row, index) => {
            const properties =
              hubSpotRecordProperties(row);
            const recordId =
              hubSpotText(row, [
                "id",
                "objectId",
                "hs_object_id",
              ]) ||
              hubSpotText(properties, [
                "hs_object_id",
                "id",
              ]);
            if (isHubSpotTicketSearch) {
              const subject =
                hubSpotText(properties, [
                  "subject",
                  "hs_ticket_subject",
                ]) || `Ticket ${recordId || index + 1}`;
              const description = hubSpotText(
                properties,
                [
                  "content",
                  "description",
                  "hs_ticket_description",
                ],
              );
              const status = hubSpotText(properties, [
                "hs_pipeline_stage",
                "status",
                "hs_ticket_status",
              ]);
              const priority = hubSpotText(properties, [
                "hs_ticket_priority",
                "priority",
              ]);
              const category = hubSpotText(properties, [
                "hs_ticket_category",
                "category",
              ]);
              const created = hubSpotDisplayDate(
                hubSpotText(row, [
                  "createdAt",
                  "created_at",
                ]) ||
                  hubSpotText(properties, [
                    "createdate",
                    "created_at",
                  ]),
              );
              const updated = hubSpotDisplayDate(
                hubSpotText(row, [
                  "updatedAt",
                  "updated_at",
                ]) ||
                  hubSpotText(properties, [
                    "hs_lastmodifieddate",
                    "updated_at",
                  ]),
              );
              return (
                <article
                  key={recordId || index}
                  className="rounded-xl border border-border bg-card p-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold leading-5">
                        {subject}
                      </p>
                      {recordId && (
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          Ticket ID: {recordId}
                        </p>
                      )}
                    </div>
                    {priority && (
                      <span className="shrink-0 rounded-full bg-muted px-2 py-1 text-[10px] font-medium capitalize">
                        {priority.replace(/_/g, " ")}
                      </span>
                    )}
                  </div>
                  {description && (
                    <p className="mt-2 line-clamp-3 text-xs leading-5 text-muted-foreground">
                      {createEmailSummary(
                        description,
                        220,
                      )}
                    </p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {status && (
                      <span className="rounded-md border border-border px-2 py-1 text-[10px] text-muted-foreground">
                        Status:{" "}
                        {status.replace(/_/g, " ")}
                      </span>
                    )}
                    {category && (
                      <span className="rounded-md border border-border px-2 py-1 text-[10px] text-muted-foreground">
                        Category:{" "}
                        {category.replace(/_/g, " ")}
                      </span>
                    )}
                  </div>
                  {(created || updated) && (
                    <p className="mt-2 text-[10px] text-muted-foreground">
                      {updated
                        ? `Updated ${updated}`
                        : `Created ${created}`}
                    </p>
                  )}
                </article>
              );
            }
            const firstName = hubSpotText(properties, [
              "firstname",
              "first_name",
            ]);
            const lastName = hubSpotText(properties, [
              "lastname",
              "last_name",
            ]);
            const fullName =
              hubSpotText(properties, [
                "name",
                "full_name",
              ]) ||
              [firstName, lastName]
                .filter(Boolean)
                .join(" ") ||
              hubSpotText(row, ["name", "label"]) ||
              `Contact ${recordId || index + 1}`;
            const email = hubSpotText(properties, [
              "email",
              "hs_email",
            ]);
            const phone = hubSpotText(properties, [
              "phone",
              "mobilephone",
              "mobile_phone",
            ]);
            const company = hubSpotText(properties, [
              "company",
              "associatedcompany",
            ]);
            const jobTitle = hubSpotText(properties, [
              "jobtitle",
              "job_title",
            ]);
            const lifecycle = hubSpotText(properties, [
              "lifecyclestage",
              "lifecyclestage_label",
            ]);
            const created = hubSpotDisplayDate(
              hubSpotText(row, [
                "createdAt",
                "created_at",
              ]) ||
                hubSpotText(properties, [
                  "createdate",
                  "created_at",
                ]),
            );
            return (
              <article
                key={recordId || email || index}
                className="rounded-xl border border-border bg-card p-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold leading-5">
                      {fullName}
                    </p>
                    {email && (
                      <p className="mt-1 break-all text-xs text-primary">
                        {email}
                      </p>
                    )}
                  </div>
                  {lifecycle && (
                    <span className="shrink-0 rounded-full bg-muted px-2 py-1 text-[10px] capitalize">
                      {lifecycle.replace(/_/g, " ")}
                    </span>
                  )}
                </div>
                <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                  {company && <p>Company: {company}</p>}
                  {jobTitle && <p>Role: {jobTitle}</p>}
                  {phone && <p>Phone: {phone}</p>}
                  {recordId && (
                    <p>Contact ID: {recordId}</p>
                  )}
                </div>
                {created && (
                  <p className="mt-2 text-[10px] text-muted-foreground">
                    Created {created}
                  </p>
                )}
              </article>
            );
          })}
          {rows.length > 10 && (
            <p className="text-[11px] text-muted-foreground">
              Showing 10 of {rows.length} results.
            </p>
          )}
        </div>
      ) : (
        <div className="rounded-lg border border-dashed border-border px-3 py-4 text-center">
          <p className="text-sm font-medium">
            No{" "}
            {isHubSpotTicketSearch
              ? "tickets"
              : "contacts"}{" "}
            found
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Try a different search value or search
            criterion.
          </p>
        </div>
      );
    }
    return rows.length ? (
      <div className="space-y-2">
        {rows.slice(0, 10).map((row, index) => {
          const isGmailFetch =
            toolSelection?.action_name ===
            "GMAIL_FETCH_EMAILS";
          const isSlackFetch =
            String(
              toolSelection?.action_name || "",
            ).toUpperCase() ===
            "SLACK_FETCH_CONVERSATION_HISTORY";
          const slackText = isSlackFetch
            ? slackMessageText(row)
            : "";
          const title = String(
            row.subject ||
              row.name ||
              row.channel_name ||
              row.email ||
              row.text ||
              row.title ||
              (isSlackFetch
                ? `Message ${index + 1}`
                : `Result ${index + 1}`),
          );
          const sender = String(
            row.from ||
              row.sender ||
              row.user_name ||
              row.username ||
              row.email ||
              row.sender_email ||
              "",
          );
          const detail = isGmailFetch
            ? emailSummary(row)
            : isSlackFetch
              ? slackMessageSummary(row)
              : emailBodyText(
                  row.summary ||
                    row.ai_summary ||
                    row.snippet ||
                    row.preview ||
                    row.body_preview ||
                    row.purpose ||
                    row.topic ||
                    row.content ||
                    row.text ||
                    "",
                );
          const emailId = String(
            row.message_id ||
              row.id ||
              row.thread_id ||
              row.messageId ||
              row.threadId ||
              "",
          );
          const subjectQuery = [
            title ? `subject:(${title})` : "",
            sender ? `from:(${sender})` : "",
          ]
            .filter(Boolean)
            .join(" ");
          const emailUrl = String(
            row.web_url ||
              row.html_url ||
              row.message_url ||
              row.gmail_url ||
              row.permalink ||
              (isGmailFetch && emailId
                ? `https://mail.google.com/mail/u/0/#all/${encodeURIComponent(emailId)}`
                : isGmailFetch && subjectQuery
                  ? `https://mail.google.com/mail/u/0/#search/${encodeURIComponent(subjectQuery)}`
                  : ""),
          );
          const date = String(
            row.date ||
              row.timestamp ||
              row.created_at ||
              row.ts ||
              "",
          );
          const handleOpenRecord = () => {
            onSelectRecord({
              subject: title,
              sender,
              date,
              summary: isSlackFetch
                ? slackText || "No readable message content was returned."
                : detail || "No readable email content was returned.",
              url: isSlackFetch ? "" : emailUrl,
              kind: isSlackFetch ? "slack" : "email",
            });
          };
          return (
            <article
              key={String(
                row.id || row.message_id || index,
              )}
              className={
                isGmailFetch || isSlackFetch
                  ? "rounded-xl border border-border/80 bg-card px-3.5 py-3 transition-colors hover:border-primary/30"
                  : "rounded-lg border border-border bg-muted/30 p-2.5"
              }
            >
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold leading-5">
                    {title}
                  </p>
                  {sender && (
                    <p className="mt-1 truncate text-[11px] text-muted-foreground">
                      {sender}
                    </p>
                  )}
                  {date && (
                    <p className="mt-1 text-[10px] text-muted-foreground/80">
                      {date}
                    </p>
                  )}
                </div>
                {(isGmailFetch || isSlackFetch) && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 shrink-0 rounded-full text-muted-foreground hover:text-primary"
                    aria-label={`View ${isSlackFetch ? "message" : "email"} details: ${title}`}
                    title={
                      isSlackFetch
                        ? "View message details"
                        : "View email summary"
                    }
                    onClick={handleOpenRecord}
                  >
                    <Eye className="h-4 w-4" />
                  </Button>
                )}
              </div>
              {isSlackFetch && (
                <p className="mt-2 line-clamp-2 text-xs leading-5 text-muted-foreground">
                  {detail}
                </p>
              )}
              {!isGmailFetch &&
                !isSlackFetch &&
                detail && (
                  <p className="mt-2 line-clamp-3 text-xs leading-5 text-muted-foreground">
                    {detail}
                  </p>
                )}
              {!isGmailFetch &&
                emailUrl.startsWith("https://") && (
                  <a
                    href={emailUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-primary hover:underline"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />{" "}
                    Open
                  </a>
                )}
            </article>
          );
        })}
      </div>
    ) : (
      <p className="text-xs text-muted-foreground">
        The provider operation completed successfully.
      </p>
    );

  };

  return (
    <>
      {message.tool_selection?.structured_action_result && (
        <div className="mt-3 w-full min-w-0 max-w-2xl">
          <TicketToolCard
            provider={actionProviderLabel(
              message.tool_selection.action_name,
            )}
            title={friendlyActionLabel(
              message.tool_selection.action_name,
              true,
            )}
            status={
              message.tool_selection.structured_action_error
                ? "failed"
                : actionResultStatus(
                    message.tool_selection.action_name,
                  )
            }
            meta={isReadAction ? `${rows.length} results` : undefined}
            expandable={isReadAction}
            preview={preview}
            compact
          >
            {renderResultContent()}
          </TicketToolCard>
        </div>
      )}
    </>
  );
}
