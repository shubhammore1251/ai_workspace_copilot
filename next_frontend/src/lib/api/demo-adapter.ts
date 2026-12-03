import type {
  AxiosAdapter,
  AxiosResponse,
  InternalAxiosRequestConfig,
} from "axios";

/**
 * Demo transport for the existing Support Copilot API client.
 * Responses follow the FastAPI contracts consumed by the current frontend.
 * Mutations update an in-memory workspace and never reach external services.
 */
export const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true";

const timestamp = () => new Date().toISOString();
const ago = (minutes: number) =>
  new Date(Date.now() - minutes * 60_000).toISOString();
const clone = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
const makeId = (prefix: string) =>
  `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
const envelope = (data: unknown, pagination?: Record<string, unknown>) => ({
  success: true,
  data,
  meta: pagination ? { pagination } : {},
  error: null,
  status_code: 200,
});

const demoUser = {
  id: "demo-user-001",
  email: "alex.morgan@acme.example",
  full_name: "Alex Morgan",
  role: "user",
  admin_mfa_enabled: false,
};
const demoWorkspace = { id: "demo-workspace-001", name: "Acme Support Team" };
const session = {
  user: demoUser,
  session: {
    id: "demo-session-001",
    expires_at: new Date(Date.now() + 86_400_000).toISOString(),
  },
  workspace: demoWorkspace,
};

const tickets: Record<string, any>[] = [
  {
    id: "demo-ticket-1042",
    customer_email: "sarah.mitchell@example.com",
    subject: "Unable to access my workspace after upgrading",
    body: "I upgraded our plan this morning, but two teammates are still seeing the free plan limits. Could you check the workspace entitlement?",
    source: "email",
    status: "awaiting_review",
    category: "account_access",
    priority: "high",
    triage: {
      category: "account_access",
      priority: "high",
      confidence: 0.96,
      signals: ["Plan upgraded", "Multiple users affected"],
      recommended_action:
        "Verify workspace entitlement and resync member access.",
    },
    resolution: {
      status: "completed",
      execution_status: "completed",
      draft_status: "available",
      draft_response:
        "Hi Sarah,\n\nI checked the workspace entitlement and found that the upgrade is still syncing for two members. Please ask them to refresh their sessions. If the limits remain, we can resync the workspace.\n\nBest,\nSupport Team",
      email_send_status: "not_sent",
      review_status: "pending",
      human_review_required: true,
    },
    resolution_insights: {
      schema_version: "1.0",
      issue: {
        summary:
          "Two workspace members still see free-plan limits after an upgrade.",
        category: "account_access",
        priority: "high",
        signals: ["Recent plan change", "Multiple members affected"],
      },
      policy: {
        references: [
          "Workspace entitlement policy",
          "Subscription synchronization guide",
        ],
        evidence_available: true,
      },
      knowledge_sources: [
        {
          source: "Workspace Knowledge Base",
          reference: "KB-ACC-014",
          excerpt:
            "Workspace entitlement changes may take several minutes to propagate to all active member sessions.",
        },
      ],
      recommended_next_action:
        "Verify entitlement synchronization and ask affected members to refresh their sessions.",
      verification_requirements: [
        "Confirm active subscription",
        "Verify affected member entitlements",
      ],
      draft: {
        status: "available",
        quality_passed: true,
        quality_issue_categories: [],
        review_status: "pending",
        human_review_required: true,
      },
      analytics: {
        issue_category: "account_access",
        policy_references: ["KB-ACC-014"],
        resolution_outcome: "pending_review",
        evidence_count: 2,
        evidence_coverage: "high",
        processing_duration_ms: 1840,
      },
    },
    delivery: {
      channel: "gmail_thread",
      available: true,
      label: "Email reply",
      description: "Reply through the connected Gmail thread",
      status: "not_sent",
      status_label: "Not sent",
      mode: "gmail",
      attempted_at: null,
      delivered_at: null,
    },
    duplicate_of: null,
    created_at: ago(1450),
    updated_at: ago(12),
  },
  {
    id: "demo-ticket-1041",
    customer_email: "james.chen@example.com",
    subject: "Invoice shows an unexpected duplicate charge",
    body: "Our finance team noticed two charges for the same invoice. Please investigate before the end of the day.",
    source: "email",
    status: "open",
    category: "billing",
    priority: "urgent",
    triage: {
      category: "billing",
      priority: "urgent",
      confidence: 0.99,
      signals: ["Duplicate charge", "Finance escalation"],
      recommended_action: "Check invoice events and billing ledger.",
    },
    resolution: null,
    resolution_insights: null,
    delivery: {
      channel: "gmail_thread",
      available: true,
      label: "Email reply",
      description: "Reply through the connected Gmail thread",
      status: "not_sent",
      status_label: "Not sent",
      mode: "gmail",
      attempted_at: null,
      delivered_at: null,
    },
    duplicate_of: null,
    created_at: ago(95),
    updated_at: ago(8),
  },
  {
    id: "demo-ticket-1039",
    customer_email: "olivia.roberts@example.com",
    subject: "Webhook events are arriving late",
    body: "Our order processing webhook has been delayed by several minutes since yesterday.",
    source: "hubspot",
    status: "in_progress",
    category: "technical",
    priority: "high",
    triage: {
      category: "technical",
      priority: "high",
      confidence: 0.93,
      signals: ["Webhook latency", "Order processing impact"],
    },
    resolution: null,
    resolution_insights: null,
    delivery: {
      channel: "unconfigured",
      available: false,
      label: "No customer conversation linked",
      description:
        "Use Ticket Assistant to add an internal note to the HubSpot ticket.",
      status: "not_sent",
      status_label: "Not sent",
      mode: null,
      attempted_at: null,
      delivered_at: null,
    },
    duplicate_of: null,
    created_at: ago(180),
    updated_at: ago(35),
  },
  {
    id: "demo-ticket-1037",
    customer_email: "noah.williams@example.com",
    subject: "Request to update account owner",
    body: "The previous account owner has left our company. We need to transfer ownership to our new administrator.",
    source: "email",
    status: "resolved",
    category: "account_access",
    priority: "normal",
    triage: {
      category: "account_access",
      priority: "normal",
      confidence: 0.97,
      signals: ["Ownership change"],
    },
    resolution: {
      status: "resolved",
      summary: "Ownership transfer instructions provided.",
      draft_response: "Hi Noah, the ownership transfer steps are...",
      email_send_status: "sent",
      review_status: "approved",
      human_review_required: false,
    },
    resolution_insights: null,
    delivery: {
      channel: "gmail_thread",
      available: true,
      label: "Email reply",
      description: "Reply through the connected Gmail thread",
      status: "sent",
      status_label: "Sent",
      mode: "gmail",
      attempted_at: ago(75),
      delivered_at: ago(74),
    },
    duplicate_of: null,
    created_at: ago(300),
    updated_at: ago(70),
  },
  {
    id: "demo-ticket-1035",
    customer_email: "emma.davis@example.com",
    subject: "How can I export monthly usage reports?",
    body: "I need a CSV export of our team's usage for the last calendar month.",
    source: "email",
    status: "resolved",
    category: "how_to",
    priority: "low",
    triage: {
      category: "how_to",
      priority: "low",
      confidence: 0.98,
      signals: ["Usage export question"],
    },
    resolution: {
      status: "resolved",
      summary: "Shared the monthly usage export steps.",
      email_send_status: "sent",
      review_status: "approved",
      human_review_required: false,
    },
    resolution_insights: null,
    delivery: {
      channel: "gmail_thread",
      available: true,
      label: "Email reply",
      description: "Reply through the connected Gmail thread",
      status: "sent",
      status_label: "Sent",
      mode: "gmail",
      attempted_at: ago(160),
      delivered_at: ago(159),
    },
    duplicate_of: null,
    created_at: ago(420),
    updated_at: ago(150),
  },
];

const connectors = [
  {
    provider: "gmail",
    name: "Gmail",
    toolkit_slug: "gmail",
    configured: true,
    logo_url: "logos:google-gmail",
    status: "active",
    available_to_use: true,
    is_implemented: true,
  },
  {
    provider: "slack",
    name: "Slack",
    toolkit_slug: "slack",
    configured: true,
    logo_url: "devicon:slack",
    status: "active",
    available_to_use: true,
    is_implemented: true,
  },
  {
    provider: "hubspot",
    name: "HubSpot",
    toolkit_slug: "hubspot",
    configured: true,
    logo_url: "thesvg-color:hubspot",
    status: "active",
    available_to_use: true,
    is_implemented: true,
  },
];
const connections: Record<string, any>[] = [
  {
    id: "demo-connection-gmail-inbound",
    provider: "gmail",
    purpose: "support_inbound",
    display_name: "support@acme.example",
    status: "connected",
    support_mailbox_id: "demo-mailbox-1",
    created_at: ago(14400),
    updated_at: ago(5),
    last_email_sync_at: ago(3),
  },
  {
    id: "demo-connection-gmail",
    provider: "gmail",
    purpose: "general",
    display_name: "support@acme.example",
    status: "connected",
    support_mailbox_id: null,
    created_at: ago(14400),
    updated_at: ago(5),
    last_email_sync_at: ago(3),
  },
  {
    id: "demo-connection-slack",
    provider: "slack",
    purpose: "general",
    display_name: "Acme Workspace",
    status: "connected",
    support_mailbox_id: null,
    created_at: ago(28800),
    updated_at: ago(20),
    last_email_sync_at: null,
  },
  {
    id: "demo-connection-hubspot",
    provider: "hubspot",
    purpose: "general",
    display_name: "Acme CRM",
    status: "connected",
    support_mailbox_id: null,
    created_at: ago(43200),
    updated_at: ago(45),
    last_email_sync_at: null,
  },
];
const mailboxes: Record<string, any>[] = [
  {
    id: "demo-mailbox-1",
    support_email: "support@acme.example",
    subject_keywords: ["support", "help", "issue"],
    batch_size: 15,
    is_enabled: true,
    created_at: ago(14400),
    updated_at: ago(5),
  },
];
const files: Record<string, any>[] = [
  {
    id: "demo-file-1",
    original_filename: "Refund and billing policy.pdf",
    extension: "pdf",
    content_type: "application/pdf",
    size_bytes: 248320,
    file_role: "workspace_document",
    artifact_type: "document",
    metadata: { pages: 12 },
    ingestion_status: "completed",
    ingestion_progress: 100,
    ingestion_stage: "indexed",
    ingestion_error: null,
    created_at: ago(7200),
    updated_at: ago(7200),
    download_url: null,
  },
  {
    id: "demo-file-2",
    original_filename: "Account access troubleshooting.docx",
    extension: "docx",
    content_type:
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    size_bytes: 98560,
    file_role: "workspace_document",
    artifact_type: "document",
    metadata: { pages: 6 },
    ingestion_status: "completed",
    ingestion_progress: 100,
    ingestion_stage: "indexed",
    ingestion_error: null,
    created_at: ago(4320),
    updated_at: ago(4320),
    download_url: null,
  },
  {
    id: "demo-file-3",
    original_filename: "Product FAQ.xlsx",
    extension: "xlsx",
    content_type:
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    size_bytes: 142080,
    file_role: "workspace_document",
    artifact_type: "document",
    metadata: { sheets: 3 },
    ingestion_status: "completed",
    ingestion_progress: 100,
    ingestion_stage: "indexed",
    ingestion_error: null,
    created_at: ago(1440),
    updated_at: ago(1440),
    download_url: null,
  },
];

const actionsByProvider: Record<string, any[]> = {
  gmail: [
    [
      "GMAIL_FETCH_EMAILS",
      "Fetch emails",
      "Read recent emails from the connected inbox.",
      "read",
      false,
      true,
      "gmail.fetch_emails",
    ],
    [
      "GMAIL_SEND_EMAIL",
      "Send email",
      "Send an email after approval.",
      "write",
      true,
      true,
      "gmail.send_email",
    ],
    [
      "GMAIL_SEND_DRAFT",
      "Send draft",
      "Send an existing draft after approval.",
      "write",
      true,
      true,
      "gmail.send_draft",
    ],
  ],
  slack: [
    [
      "SLACK_LIST_CONVERSATIONS",
      "List channels",
      "List channels in the connected Slack workspace.",
      "read",
      false,
      true,
      "slack.list_channels",
    ],
    [
      "SLACK_FETCH_CONVERSATION_HISTORY",
      "Read channel messages",
      "Read recent messages from a channel.",
      "read",
      false,
      true,
      "slack.read_channel_messages",
    ],
    [
      "SLACK_CHAT_POST_MESSAGE",
      "Post message",
      "Post a message after approval.",
      "write",
      true,
      true,
      "slack.post_message",
    ],
  ],
  hubspot: [
    [
      "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
      "Search contacts",
      "Search HubSpot contacts by criteria.",
      "read",
      false,
      true,
      "hubspot.find_contacts",
    ],
    [
      "HUBSPOT_SEARCH_TICKETS",
      "Search tickets",
      "Search HubSpot support tickets.",
      "read",
      false,
      true,
      "hubspot.find_tickets",
    ],
    [
      "HUBSPOT_CREATE_TICKET",
      "Create ticket",
      "Create a HubSpot support ticket after approval.",
      "write",
      true,
      true,
      "hubspot.create_ticket",
    ],
    [
      "HUBSPOT_UPDATE_TICKET",
      "Update ticket",
      "Update a HubSpot support ticket after approval.",
      "write",
      true,
      true,
      "hubspot.update_ticket",
    ],
    [
      "HUBSPOT_CREATE_NOTE",
      "Add internal ticket note",
      "Create an internal CRM note associated with a HubSpot ticket.",
      "write",
      true,
      true,
      "hubspot.add_internal_ticket_note",
    ],
  ],
};
const actionSchema = (name: string) => {
  const fields: Record<string, Record<string, unknown>> = {
    GMAIL_FETCH_EMAILS: {
      query: { type: "string", description: "Gmail search query" },
    },
    GMAIL_GET_EMAIL: {
      message_id: { type: "string", description: "Gmail message ID" },
    },
    GMAIL_SEND_DRAFT: {
      draft_id: { type: "string", description: "Existing Gmail draft ID" },
    },
    GMAIL_CREATE_DRAFT: {
      to: { type: "string" },
      subject: { type: "string" },
      body: { type: "string" },
    },
    GMAIL_SEND_EMAIL: {
      to: { type: "string" },
      subject: { type: "string" },
      body: { type: "string" },
    },
    SLACK_LIST_CONVERSATIONS: {
      limit: { type: "integer", description: "Maximum number of channels" },
    },
    SLACK_FETCH_CONVERSATION_HISTORY: {
      channel: { type: "string", description: "Slack channel ID" },
      limit: { type: "integer" },
    },
    SLACK_CHAT_POST_MESSAGE: {
      channel: { type: "string", description: "Slack channel ID" },
      text: { type: "string", description: "Message text" },
    },
    HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA: {
      filterGroups: { type: "array" },
      properties: { type: "array" },
      limit: { type: "integer" },
    },
    HUBSPOT_SEARCH_TICKETS: {
      query: { type: "string", description: "Ticket search query" },
      limit: { type: "integer" },
    },
    HUBSPOT_CREATE_TICKET: {
      subject: { type: "string", description: "Ticket subject" },
      content: { type: "string", description: "Ticket description" },
      hs_pipeline: { type: "string", description: "HubSpot pipeline ID" },
      hs_pipeline_stage: { type: "string", description: "Pipeline stage ID" },
      hs_ticket_priority: {
        type: "string",
        description: "HubSpot ticket priority",
      },
    },
    HUBSPOT_UPDATE_TICKET: {
      ticket_id: { type: "string" },
      properties: { type: "object" },
    },
    HUBSPOT_CREATE_NOTE: {
      hubspot_ticket_id: { type: "string" },
      body: { type: "string", description: "Internal note content" },
    },
  };
  return { type: "object", properties: fields[name] ?? {} };
};
const getProvider = (connectionId: string) =>
  connections.find((c) => c.id === connectionId)?.provider ??
  (connectionId.includes("slack")
    ? "slack"
    : connectionId.includes("hubspot")
      ? "hubspot"
      : "gmail");
const toAction = (row: any[]) => ({
  name: row[0],
  label: row[1],
  description: row[2],
  access: row[3],
  requires_approval: row[4],
  ticket_assistant: row[5],
  user_action_id: row[6],
  input_schema: actionSchema(row[0]),
});

const rules: Record<string, any>[] = [
  {
    id: "demo-rule-1",
    name: "Urgent billing escalation",
    description:
      "Notify the support channel when a billing ticket is marked urgent.",
    trigger_event: "ticket_urgent",
    connection_id: "demo-connection-slack",
    provider: "slack",
    tool_name: "SLACK_SEND_MESSAGE",
    arguments_template: {
      channel: "#support-escalations",
      text: "Urgent billing ticket requires review.",
    },
    conditions: {
      logic: "all",
      rules: [{ field: "category", operator: "equals", value: "billing" }],
    },
    is_enabled: true,
    execution_mode: "approval",
    created_at: ago(11520),
    updated_at: ago(1440),
  },
  {
    id: "demo-rule-2",
    name: "Acknowledge new support emails",
    description: "Process new messages from the monitored support mailbox.",
    trigger_event: "ticket_created",
    connection_id: "demo-connection-gmail",
    provider: "gmail",
    tool_name: "GMAIL_SEND_EMAIL",
    arguments_template: {
      to: "{{ticket.customer_email}}",
      subject: "We received your request",
      body: "Thanks for contacting support.",
    },
    conditions: { logic: "all", rules: [] },
    is_enabled: true,
    execution_mode: "auto",
    created_at: ago(20160),
    updated_at: ago(2880),
  },
];
const createWorkflowStages = (requiresHumanReview: boolean) => [
  {
    key: "ticket_received",
    label: "Ticket received",
    status: "completed",
    description: "Ticket was received and added to the support inbox.",
  },
  {
    key: "triage",
    label: "Ticket triage",
    status: "completed",
    description: "Classified intent, category and urgency.",
  },
  {
    key: "knowledge_retrieval",
    label: "Knowledge retrieval",
    status: "completed",
    description:
      "Retrieved relevant workspace knowledge and supporting evidence.",
  },
  {
    key: "draft_generation",
    label: "Draft generation",
    status: "completed",
    description: "Generated and evaluated a grounded response draft.",
  },
  {
    key: "human_review",
    label: "Human review",
    status: requiresHumanReview ? "pending_approval" : "completed",
    description: requiresHumanReview
      ? "The generated response is waiting for a support agent to review and approve it."
      : "The generated response passed human review.",
  },
  {
    key: "outcome_recorded",
    label: "Outcome recorded",
    status: requiresHumanReview ? "pending" : "completed",
    description: requiresHumanReview
      ? "The outcome will be recorded after the pending review is completed."
      : "The workflow outcome was recorded successfully.",
  },
];
const workflowRuns: Record<string, any>[] = tickets
  .slice(0, 3)
  .map((ticket, index) => ({
    id: `demo-run-${index + 1}`,
    ticket_id: ticket.id,
    ticket_subject: ticket.subject,
    ticket_status: ticket.status,
    source: ticket.source,
    priority: ticket.priority,
    category: ticket.category,
    status: ticket.resolution?.human_review_required
      ? "awaiting_review"
      : "completed",
    stages: createWorkflowStages(
      Boolean(ticket.resolution?.human_review_required),
    ),
    error_message: null,
    started_at: ago(20 + index * 10),
    completed_at: ago(19 + index * 10),
    created_at: ago(20 + index * 10),
    updated_at: ago(19 + index * 10),
  }));
const executions: Record<string, any>[] = [
  {
    id: "demo-execution-1",
    rule_id: "demo-rule-1",
    rule_name: "Urgent billing escalation",
    ticket_id: tickets[1].id,
    ticket_subject: tickets[1].subject,
    trigger_event: "ticket_urgent",
    pending_action_id: null,
    status: "completed",
    execution_mode: "approval",
    decision: "approved",
    detail: "Escalation message prepared and approved in the demo.",
    error: null,
    retryable: false,
    attempt_count: 1,
    result: { channel: "#support-escalations", simulated: true },
    created_at: ago(8),
  },
];
const pendingActions: Record<string, any>[] = [];
const conversations = new Map<string, Record<string, any>[]>();
const ticketConversations = new Map<string, Record<string, any>[]>();
const ticketExecutions = new Map<string, Record<string, any>>();
const chatExecutions = new Map<string, Record<string, any>>();
const credentials: Record<string, any>[] = [
  {
    id: "demo-credential-1",
    name: "Demo API client",
    client_id: "sc_demo_••••••••",
    status: "active",
    created_at: ago(14400),
    revoked_at: null,
    last_used_at: ago(5),
  },
];
const insights = {
  generated_at: ago(3),
  period_days: 30,
  comparison_period_days: 30,
  metrics: {
    total_tickets: 428,
    total_tickets_change_pct: 12.4,
    resolution_rate: 91.6,
    resolution_rate_change_pp: 4.2,
    avg_resolution_time_hours: 2.8,
    avg_resolution_time_note: "Compared with the previous 30 days",
    open_tickets: 18,
    awaiting_review_tickets: 7,
    escalated_tickets: 4,
  },
  ticket_volume: Array.from({ length: 14 }, (_, i) => ({
    date: new Date(Date.now() - (13 - i) * 86_400_000)
      .toISOString()
      .slice(0, 10),
    incoming: [18, 22, 16, 27, 24, 31, 19, 23, 29, 25, 34, 28, 32, 30][i],
  })),
  resolution_distribution: [
    { status: "resolved", count: 392 },
    { status: "open", count: 18 },
    { status: "awaiting_review", count: 11 },
    { status: "escalated", count: 7 },
  ],
  human_review_outcomes: [
    { outcome: "approved", count: 86 },
    { outcome: "edited", count: 19 },
    { outcome: "rejected", count: 4 },
  ],
  categories: [
    { category: "billing", count: 132 },
    { category: "technical", count: 108 },
    { category: "account_access", count: 91 },
    { category: "how_to", count: 64 },
    { category: "other", count: 33 },
  ],
  priorities: [
    { priority: "urgent", count: 21 },
    { priority: "high", count: 104 },
    { priority: "normal", count: 241 },
    { priority: "low", count: 62 },
  ],
  category_trends: [
    {
      category: "billing",
      buckets: [
        { date: "2026-11-01", tickets: 34 },
        { date: "2026-11-15", tickets: 42 },
      ],
      latest_bucket_tickets: 42,
      previous_bucket_tickets: 34,
      change_pct: 23.5,
    },
  ],
  ai_insights: {
    status: "available",
    result: {
      schema_version: "1.0",
      status: "available",
      executive_summary:
        "Ticket volume increased moderately while resolution performance improved. Billing questions remain the largest recurring category.",
      business_insights: [
        {
          title: "Billing volume is increasing",
          summary:
            "Billing tickets represent the largest category this period.",
          evidence: {
            ticket_ids: [tickets[1].id],
            tickets: [
              {
                ticket_id: tickets[1].id,
                subject: tickets[1].subject,
                body_excerpt: tickets[1].body,
                category: "billing",
                priority: "urgent",
                status: "open",
                created_at: tickets[1].created_at,
              },
            ],
          },
        },
      ],
      recurring_issues: [],
      recommendations: [],
      generated_at: ago(3),
      period_days: 30,
      model: "Demo fixture",
    },
    generated_at: ago(3),
    refresh_queued: false,
  },
  data_quality: {
    ticket_records_analyzed: 428,
    resolution_time_available: true,
  },
};

const getParams = (config: InternalAxiosRequestConfig) =>
  (config.params ?? {}) as Record<string, any>;
const getBody = (config: InternalAxiosRequestConfig): Record<string, any> => {
  const data = config.data;
  if (!data) return {};
  if (typeof data === "string") {
    try {
      return JSON.parse(data);
    } catch {
      return {};
    }
  }
  if (typeof FormData !== "undefined" && data instanceof FormData) {
    const upload = data.get("file");
    const filename =
      typeof File !== "undefined" && upload instanceof File
        ? upload.name
        : "Demo uploaded document.pdf";
    return { filename };
  }
  return typeof data === "object" ? (data as Record<string, any>) : {};
};
const paginate = <T>(items: T[], params: Record<string, any>) => {
  const limit = Math.max(1, Number(params.limit ?? 20));
  const offset = Math.max(0, Number(params.offset ?? 0));
  return {
    items: items.slice(offset, offset + limit),
    total: items.length,
    pagination: {
      total: items.length,
      limit,
      offset,
      has_more: offset + limit < items.length,
    },
  };
};
const findTicket = (id: string) =>
  tickets.find((ticket) => ticket.id === id) ?? tickets[0];
const providerFromAction = (name: string) =>
  name.toUpperCase().startsWith("SLACK_")
    ? "slack"
    : name.toUpperCase().startsWith("HUBSPOT_")
      ? "hubspot"
      : "gmail";
const stableHash = (value: unknown) => {
  const seed = JSON.stringify(value);
  let hash = 2166136261;
  for (let index = 0; index < seed.length; index += 1)
    hash = Math.imul(hash ^ seed.charCodeAt(index), 16777619);
  const hex = (hash >>> 0).toString(16).padStart(8, "0");
  return hex.repeat(8);
};

function ticketSummary() {
  const count = (status: string) =>
    tickets.filter((ticket) => ticket.status === status).length;
  return {
    total: 428,
    open: 18 + count("open") - 1,
    awaiting_review: 7 + count("awaiting_review") - 1,
    escalated: 4 + count("escalated"),
    inbox_badge: 25 + count("awaiting_review") - 1,
    by_status: {
      open: 18 + count("open") - 1,
      awaiting_review: 7 + count("awaiting_review") - 1,
      in_progress: 11 + count("in_progress") - 1,
      resolved: 392 + count("resolved") - 2,
    },
  };
}

function createPendingAction(input: {
  conversationId: string;
  originMessageId: string;
  provider: string;
  toolName: string;
  args: Record<string, unknown>;
  ticket?: boolean;
}) {
  const id = makeId("demo-pending");
  const action = {
    id,
    conversation_id: input.ticket ? null : input.conversationId,
    origin_message_id: input.ticket ? null : input.originMessageId,
    ticket_conversation_id: input.ticket ? input.conversationId : null,
    ticket_origin_message_id: input.ticket ? input.originMessageId : null,
    connector_connection_id:
      connections.find(
        (connection) =>
          connection.provider === input.provider &&
          connection.purpose === "general",
      )?.id ?? `demo-connection-${input.provider}`,
    provider: input.provider,
    tool_name: input.toolName,
    operation_type: "write",
    summary: `${input.toolName.replaceAll("_", " ").toLowerCase()} requires your approval`,
    arguments: clone(input.args),
    arguments_sha256: stableHash(input.args),
    status: "pending_approval",
    requested_at: timestamp(),
    expires_at: new Date(Date.now() + 86_400_000).toISOString(),
    approved_at: null,
    denied_at: null,
    executed_at: null,
    result: null,
    error_code: null,
  };
  pendingActions.unshift(action);
  return action;
}

function createAssistantToolMessage(
  action: Record<string, any>,
  conversationId: string,
) {
  return {
    id: makeId("demo-assistant-message"),
    conversation_id: conversationId,
    role: "assistant",
    content: `I prepared ${action.tool_name.replaceAll("_", " ").toLowerCase()} for review. Please check the action details before approving it.`,
    citations: [],
    tool_selection: {
      kind: "pending_action",
      pending_action_id: action.id,
      provider: action.provider,
      tool_name: action.tool_name,
      operation_type: action.operation_type,
      summary: action.summary,
      arguments: clone(action.arguments),
      arguments_sha256: action.arguments_sha256,
      status: action.status,
    },
    created_at: timestamp(),
  };
}

function responseFor(config: InternalAxiosRequestConfig): {
  data: unknown;
  status?: number;
  headers?: Record<string, string>;
  pagination?: Record<string, unknown>;
} {
  const method = String(config.method ?? "get").toUpperCase();
  const url =
    String(config.url ?? "")
      .split("?")[0]
      .replace(/^\/api\/v1/, "")
      .replace(/\/+$/, "") || "/";
  const params = getParams(config);
  const body = getBody(config);

  // Authentication and onboarding: demo mode uses a fixed, non-privileged sample workspace.
  if (["/auth/session", "/auth/me"].includes(url))
    return { data: url.endsWith("/me") ? demoUser : session };
  if (url === "/auth/csrf") return { data: { csrf_token: "demo-csrf-token" } };
  if (url === "/auth/logout")
    return { data: { message: "Demo session ended." } };
  if (url === "/auth/sessions")
    return {
      data: [
        {
          id: "demo-session-001",
          current: true,
          user_agent: "Demo browser",
          ip_address: "127.0.0.1",
          created_at: ago(120),
          last_active_at: timestamp(),
        },
      ],
    };
  if (url.startsWith("/auth/sessions/") && method === "DELETE")
    return { data: { message: "Demo session revoked." } };
  if (url === "/onboarding/status")
    return { data: { completed: true, skipped: false, status: "completed" } };
  if (url === "/onboarding/complete" || url === "/onboarding/skip")
    return { data: { message: "Demo onboarding state updated." } };
  if (url.includes("/debug-access")) return { data: { authorized: false } };

  // Dashboard and ticket inbox.
  if (url === "/dashboard/summary")
    return {
      data: {
        generated_at: timestamp(),
        cache_ttl_seconds: 60,
        cache: { hit: true, ttl_seconds: 52 },
        tickets: {
          total: 428,
          open: 18,
          pending_review: 7,
          resolved_today: 32,
          resolved_change_pct: 8.3,
          resolved_yesterday: 29,
          resolved_previous_day: 26,
        },
        ticket_volume_last_7_days: insights.ticket_volume
          .slice(-7)
          .map((row, i) => ({
            ...row,
            resolved: [15, 19, 18, 22, 20, 25, 27][i],
          })),
        tickets_by_category: clone(insights.categories),
        metric_notes: ["Demonstration workspace data."],
      },
    };
  if (url === "/dashboard/recent-tickets")
    return {
      data: {
        items: tickets
          .slice(0, 5)
          .map(
            ({
              id,
              subject,
              customer_email,
              status,
              priority,
              category,
              source,
              created_at,
              updated_at,
            }) => ({
              id,
              subject,
              customer_email,
              status,
              priority,
              category,
              source,
              created_at,
              updated_at,
            }),
          ),
        generated_at: timestamp(),
      },
    };
  if (url === "/dashboard/ai-activity")
    return {
      data: {
        items: [
          {
            id: "demo-activity-1",
            title: "Ticket classified",
            detail: "Billing issue · Urgent priority",
            status: "completed",
            occurred_at: ago(8),
            kind: "triage",
          },
          {
            id: "demo-activity-2",
            title: "Knowledge retrieved",
            detail: "Three relevant policy passages found",
            status: "completed",
            occurred_at: ago(18),
            kind: "knowledge",
          },
        ],
        generated_at: timestamp(),
      },
    };
  if (url === "/tickets" && method === "POST") {
    const created = {
      id: makeId("demo-ticket"),
      customer_email: body.customer_email ?? null,
      subject: body.subject ?? "New support request",
      body: body.body ?? "A new sample support request was created.",
      source: body.source ?? "portal",
      status: "open",
      category: body.category ?? "other",
      priority: body.priority ?? "normal",
      triage: null,
      resolution: null,
      resolution_insights: null,
      delivery: {
        channel: "unconfigured",
        available: false,
        label: "Delivery not configured",
        description: "No supported delivery destination is configured.",
        status: "not_sent",
        status_label: "Not sent",
        mode: null,
        attempted_at: null,
        delivered_at: null,
      },
      duplicate_of: null,
      created_at: timestamp(),
      updated_at: timestamp(),
    };
    tickets.unshift(created);
    return { data: clone(created) };
  }
  if (url === "/tickets/summary") return { data: ticketSummary() };
  if (url === "/tickets" && method === "GET") {
    let filtered = [...tickets];
    for (const key of ["status", "priority", "category", "source"] as const)
      if (params[key])
        filtered = filtered.filter((ticket) => ticket[key] === params[key]);
    if (params.search)
      filtered = filtered.filter((ticket) =>
        `${ticket.subject} ${ticket.body} ${ticket.customer_email}`
          .toLowerCase()
          .includes(String(params.search).toLowerCase()),
      );
    const page = paginate(filtered, params);
    return {
      data: {
        items: page.items,
        total: page.total,
        limit: page.pagination.limit,
        offset: page.pagination.offset,
      },
    };
  }
  if (url === "/tickets/lookup")
    return {
      data: {
        ticket: clone(tickets[0]),
        intelligence: {
          summary:
            "The ticket is classified as an account-access issue. Entitlement synchronization is the recommended next check.",
          version: 1,
          indexed: true,
        },
      },
    };
  if (url === "/tickets/sync/hubspot" && method === "POST")
    return {
      data: {
        provider: "hubspot",
        connection_id: params.connection_id ?? "demo-connection-hubspot",
        action: "sync_tickets",
        fetched: 3,
        imported: 2,
        skipped: 1,
        failed: 0,
        has_more: false,
        next_cursor: null,
        errors: [],
      },
    };

  const ticketMatch = url.match(/^\/tickets\/([^/]+)(?:\/(.*))?$/);
  if (ticketMatch) {
    const ticketId = ticketMatch[1];
    const tail = ticketMatch[2] ?? "";
    const ticket = findTicket(ticketId);
    if (!tail && method === "GET") return { data: clone(ticket) };
    if (!tail && method === "PATCH") {
      Object.assign(ticket, body, { updated_at: timestamp() });
      return { data: clone(ticket) };
    }
    if (!tail && method === "DELETE") {
      const index = tickets.findIndex((item) => item.id === ticketId);
      if (index >= 0) tickets.splice(index, 1);
      return { data: null, status: 204 };
    }
    if (tail === "intelligence")
      return {
        data: {
          ticket_id: ticketId,
          summary:
            "The customer reports an issue affecting their support workflow. The request has been classified and supporting evidence is available.",
          facts: {
            customer: ticket.customer_email,
            source: ticket.source,
            category: ticket.category,
            priority: ticket.priority,
          },
          investigation:
            "Reviewed the ticket and matched it with workspace policy and recent support activity.",
          resolution_summary: ticket.resolution?.summary ?? null,
          policy_references: [
            {
              title: "Account access policy",
              source: "Workspace Knowledge Base",
              reference: "KB-ACC-014",
            },
          ],
          version: 1,
          indexed: true,
          updated_at: ticket.updated_at,
        },
      };
    if (tail === "resolve" && method === "POST") {
      ticket.resolution = {
        ...(ticket.resolution ?? {}),
        status: "completed",
        execution_status: "completed",
        draft_status: "available",
        draft_response:
          ticket.resolution?.draft_response ??
          `Hi ${ticket.customer_email?.split("@")[0] ?? "there"},\n\nThank you for contacting our support team. We reviewed your request and prepared the next steps.\n\nBest,\nSupport Team`,
        email_send_status: "not_sent",
        review_status: "pending",
        human_review_required: true,
      };
      ticket.updated_at = timestamp();
      return { data: clone(ticket) };
    }
    if (tail === "review" && method === "POST") {
      const decision = String(params.decision ?? "approve");
      if (decision === "edit" && typeof params.draft_response === "string")
        ticket.resolution = {
          ...(ticket.resolution ?? {}),
          draft_response: params.draft_response,
          status: "completed",
          review_status: "pending",
          human_review_required: true,
        };
      else if (decision === "approve") {
        ticket.resolution = {
          ...(ticket.resolution ?? {}),
          status: "resolved",
          review_status: "approved",
          human_review_required: false,
          email_send_status: "sent",
          email_send_error: null,
          email_sent_at: timestamp(),
          email_send_attempted_at: timestamp(),
        };
        ticket.delivery = {
          ...ticket.delivery,
          status: "sent",
          status_label: "Sent",
          attempted_at: timestamp(),
          delivered_at: timestamp(),
        };
        ticket.status = "resolved";
      } else if (decision === "reject") {
        ticket.resolution = {
          ...(ticket.resolution ?? {}),
          status: "rejected",
          review_status: "rejected",
          human_review_required: false,
          email_send_status: "not_sent",
        };
        ticket.status = "open";
      } else if (decision === "escalate") {
        ticket.resolution = {
          ...(ticket.resolution ?? {}),
          review_status: "escalated",
          human_review_required: false,
        };
        ticket.status = "escalated";
      } else if (decision === "resolve") {
        ticket.resolution = {
          ...(ticket.resolution ?? {}),
          status: "resolved",
          human_review_required: false,
        };
        ticket.status = "resolved";
      }
      ticket.updated_at = timestamp();
      return { data: clone(ticket) };
    }
    if (tail === "send" && method === "POST") {
      ticket.resolution = {
        ...(ticket.resolution ?? {}),
        email_send_status: "sent",
        email_send_error: null,
        email_sent_at: timestamp(),
        email_send_attempted_at: timestamp(),
      };
      ticket.delivery = {
        ...ticket.delivery,
        status: "sent",
        status_label: "Sent",
        attempted_at: timestamp(),
        delivered_at: timestamp(),
      };
      ticket.status = "resolved";
      ticket.updated_at = timestamp();
      return { data: clone(ticket) };
    }
    if (tail === "chat/action-metadata") {
      const provider = getProvider(String(params.connection_id ?? ""));
      return {
        data: {
          provider,
          channels: [
            {
              id: "C_SUPPORT",
              name: "support",
              num_members: 14,
              purpose: "Customer support",
            },
            {
              id: "C_ESCALATIONS",
              name: "support-escalations",
              num_members: 8,
              purpose: "Urgent escalations",
            },
          ],
          drafts: [
            {
              id: "draft-1",
              subject: `Re: ${ticket.subject}`,
              to: ticket.customer_email,
            },
          ],
          fields: {
            // Keep both display aliases and the exact HubSpot property names
            // used by the structured action payload.
            priority: {
              label: "Priority",
              options: [
                { label: "Low", value: "LOW" },
                { label: "Medium", value: "MEDIUM" },
                { label: "High", value: "HIGH" },
                { label: "Urgent", value: "URGENT" },
              ],
            },
            hs_ticket_priority: {
              label: "Priority",
              options: [
                { label: "Low", value: "LOW" },
                { label: "Medium", value: "MEDIUM" },
                { label: "High", value: "HIGH" },
                { label: "Urgent", value: "URGENT" },
              ],
            },
            status: {
              label: "Pipeline stage",
              options: [{ label: "Open", value: "4609962707" }],
            },
            hs_pipeline_stage: {
              label: "Pipeline stage",
              options: [{ label: "Open", value: "4609962707" }],
            },
          },
          pipelines: [
            {
              id: "0",
              value: "0",
              label: "Support Pipeline",
              stages: [
                {
                  id: "4609962707",
                  value: "4609962707",
                  label: "Open",
                },
              ],
            },
          ],
          ticket_priorities: [
            { label: "Low", value: "LOW" },
            { label: "Medium", value: "MEDIUM" },
            { label: "High", value: "HIGH" },
            { label: "Urgent", value: "URGENT" },
          ],
          metadata_available: true,
        },
      };
    }
    if (tail === "chat" && method === "POST") {
      const conversationId = String(
        body.conversation_id || `demo-ticket-conversation-${ticketId}`,
      );
      const messages = ticketConversations.get(conversationId) ?? [];
      const userMessage = {
        id: makeId("demo-ticket-message"),
        role: "user",
        content: body.message ?? "Please investigate this ticket.",
        citations: [],
        tool_selection: body.selected_action_name
          ? {
              connection_id: body.selected_connection_id,
              action_name: body.selected_action_name,
            }
          : null,
        created_at: timestamp(),
      };
      messages.push(userMessage);
      ticketConversations.set(conversationId, messages);
      const executionId = makeId("demo-ticket-execution");
      const selectedAction = String(body.selected_action_name ?? "");
      const provider = selectedAction ? providerFromAction(selectedAction) : "";
      const draftAction = String(body.draft_request?.action ?? selectedAction);
      const draftText =
        provider === "slack" || draftAction.toLowerCase().includes("slack")
          ? `Update: ${ticket.subject}\\n\\nWe are investigating this request and will share the next steps with the support team.`
          : provider === "hubspot" ||
              draftAction.toLowerCase().includes("hubspot")
            ? `Internal note — ${ticket.subject}\\n\\nCustomer issue: ${ticket.body}\\n\\nNext step: Review the ticket context and coordinate the required follow-up.`
            : `Hi ${ticket.customer_email?.split("@")[0] ?? "there"},\\n\\nThank you for contacting our support team. We reviewed your request and are working on the next steps.\\n\\nBest,\\nSupport Team`;
      const pendingAction = null;
      const assistantMessage = body.draft_request
        ? {
            id: makeId("demo-assistant-message"),
            conversation_id: conversationId,
            role: "assistant",
            content: `Here is a draft for ${draftAction.replaceAll("_", " ").toLowerCase()}.`,
            citations: [],
            tool_selection: null,
            created_at: timestamp(),
          }
        : {
            id: makeId("demo-assistant-message"),
            conversation_id: conversationId,
            role: "assistant",
            content:
              "I reviewed the ticket, checked the relevant workspace knowledge and prepared a grounded recommendation. The next step is to verify the workspace entitlement for the affected members.",
            citations: [
              {
                source_type: "knowledge_base",
                source: "Workspace Knowledge Base",
                title: "Account access troubleshooting",
                citation: "KB-ACC-014",
                excerpt:
                  "Entitlement changes may take several minutes to propagate to active member sessions.",
              },
            ],
            tool_selection: null,
            created_at: timestamp(),
          };
      const execution = {
        id: executionId,
        status: "completed",
        error: null,
        result: {
          message: assistantMessage.content,
          citations: assistantMessage.citations,
        },
        draft_result: body.draft_request
          ? {
              action: draftAction,
              subject: `Re: ${ticket.subject}`,
              // The existing HubSpot create-ticket form reads `description`,
              // while Gmail and internal-note forms read `body`.
              ...(draftAction === "hubspot_create_ticket"
                ? { description: draftText }
                : {}),
              body: draftText,
              text: draftText,
              message: draftText,
              content: draftText,
            }
          : null,
        action_name: selectedAction || null,
        conversation_id: conversationId,
        pending_action: pendingAction,
      };
      ticketExecutions.set(executionId, execution);
      // The real worker persists the assistant/tool result as a conversation message.
      messages.push(assistantMessage);
      ticketConversations.set(conversationId, messages);
      return {
        data: {
          execution_id: executionId,
          conversation_id: conversationId,
          ticket_id: ticketId,
          status: "queued",
          user_message: userMessage,
        },
      };
    }
    const executionMatch = tail.match(/^chat\/executions\/([^/]+)$/);
    if (executionMatch && method === "GET")
      return {
        data: clone(
          ticketExecutions.get(executionMatch[1]) ?? {
            id: executionMatch[1],
            status: "completed",
            error: null,
            conversation_id: `demo-ticket-conversation-${ticketId}`,
            pending_action: null,
            result: { message: "Demo execution completed." },
          },
        ),
      };
    if (tail.match(/^chat\/executions\/[^/]+\/retry$/) && method === "POST")
      return {
        data: {
          execution_id: makeId("demo-ticket-execution"),
          conversation_id: `demo-ticket-conversation-${ticketId}`,
          ticket_id: ticketId,
          status: "queued",
          user_message: {
            id: makeId("demo-message"),
            role: "user",
            content: "Retry the previous tool action",
            citations: [],
            created_at: timestamp(),
          },
        },
      };
    if (tail === "chat/actions" && method === "POST") {
      const actionName = String(body.action_name ?? "");
      const provider = providerFromAction(actionName);
      const conversationId = String(
        body.conversation_id ?? `demo-ticket-conversation-${ticketId}`,
      );
      const executionId = makeId("demo-action-execution");
      const metadata = toAction(
        (actionsByProvider[provider] ?? []).find(
          (row) => row[0] === actionName,
        ) ?? [
          actionName,
          actionName,
          "Demo action",
          "read",
          false,
          true,
          `demo.${actionName.toLowerCase()}`,
        ],
      );
      const submittedArguments = clone(body.arguments ?? {});
      const submittedMessage = {
        id: makeId("demo-ticket-message"),
        role: "user",
        content: `Submitted ${provider} action: ${metadata.label}`,
        citations: [],
        tool_selection: {
          provider,
          action_name: actionName,
          connection_id: body.connection_id,
          structured_form: true,
          arguments: submittedArguments,
        },
        created_at: timestamp(),
      };

      // Demo write actions complete as simulated tool executions. They must
      // render the same structured success card as the real Composio result,
      // but must never contact Gmail, Slack or HubSpot.
      const resultData =
        provider === "slack"
          ? {
              ok: true,
              ts: String(Date.now() / 1000),
              channel: submittedArguments.channel ?? "C_SUPPORT",
              message: {
                ts: String(Date.now() / 1000),
                team: "T_DEMO_WORKSPACE",
                text:
                  submittedArguments.text ??
                  "A sample Slack message was posted successfully.",
                type: "message",
                user: "U_DEMO_USER",
              },
            }
          : provider === "hubspot" && actionName === "HUBSPOT_CREATE_TICKET"
            ? {
                id: makeId("demo-hs-ticket"),
                url: "https://app.hubspot.com/",
                archived: false,
                createdAt: timestamp(),
                updatedAt: timestamp(),
                properties: {
                  subject: submittedArguments.subject ?? "Demo support ticket",
                  content: submittedArguments.content ?? "",
                  hs_pipeline: submittedArguments.hs_pipeline ?? "0",
                  hs_pipeline_stage:
                    submittedArguments.hs_pipeline_stage ?? "4609962707",
                  hs_ticket_priority:
                    submittedArguments.hs_ticket_priority ?? "MEDIUM",
                },
              }
            : provider === "hubspot" && actionName === "HUBSPOT_CREATE_NOTE"
              ? {
                  id: makeId("demo-hs-note"),
                  url: "https://app.hubspot.com/",
                  archived: false,
                  createdAt: timestamp(),
                  updatedAt: timestamp(),
                  properties: {
                    hs_note_body: submittedArguments.body ?? "",
                    hs_ticket_id:
                      submittedArguments.hubspot_ticket_id ??
                      submittedArguments.ticket_id ??
                      "",
                  },
                }
              : provider === "hubspot"
                ? {
                    id:
                      submittedArguments.ticket_id ?? makeId("demo-hs-record"),
                    properties: clone(submittedArguments.properties ?? {}),
                    updatedAt: timestamp(),
                  }
                : {
                    id: makeId("demo-gmail-message"),
                    threadId: makeId("demo-gmail-thread"),
                    labelIds: ["SENT"],
                    to: submittedArguments.to ?? "",
                    subject: submittedArguments.subject ?? "",
                  };

      const result = {
        data: resultData,
        error: null,
        successful: true,
      };
      const successMessage =
        provider === "slack" && actionName === "SLACK_CHAT_POST_MESSAGE"
          ? "Slack message posted successfully."
          : provider === "hubspot" && actionName === "HUBSPOT_CREATE_TICKET"
            ? "HubSpot ticket created successfully."
            : provider === "hubspot" && actionName === "HUBSPOT_CREATE_NOTE"
              ? "HubSpot internal note added successfully."
              : provider === "hubspot" && actionName === "HUBSPOT_UPDATE_TICKET"
                ? "HubSpot ticket updated successfully."
                : provider === "gmail" && actionName.startsWith("GMAIL_SEND")
                  ? "Email sent successfully."
                  : `${metadata.label} completed successfully.`;

      const assistantMessage = {
        id: makeId("demo-assistant-message"),
        conversation_id: conversationId,
        role: "assistant",
        content: successMessage,
        citations: [],
        tool_selection: {
          result,
          provider,
          action_name: actionName,
          execution_id: executionId,
          structured_action_result: true,
        },
        created_at: timestamp(),
      };
      const messages = ticketConversations.get(conversationId) ?? [];
      messages.push(submittedMessage, assistantMessage);
      ticketConversations.set(conversationId, messages);
      const execution = {
        id: executionId,
        execution_id: executionId,
        status: "completed",
        error: null,
        result,
        conversation_id: conversationId,
        pending_action: null,
        action_name: actionName,
        created_at: timestamp(),
        started_at: timestamp(),
        completed_at: timestamp(),
      };
      ticketExecutions.set(executionId, execution);
      return {
        data: {
          ticket_id: ticketId,
          conversation_id: conversationId,
          execution_id: executionId,
          provider,
          action_name: actionName,
          status: "queued",
        },
      };
    }
    if (tail === "conversations" && method === "GET")
      return {
        data: [
          {
            id: `demo-ticket-conversation-${ticketId}`,
            ticket_id: ticketId,
            title: "Ticket investigation",
            created_at: ago(30),
            updated_at: ago(2),
          },
        ],
      };
    if (tail === "conversations" && method === "POST") {
      const id = `demo-ticket-conversation-${ticketId}`;
      if (!ticketConversations.has(id)) ticketConversations.set(id, []);
      return {
        data: {
          id,
          ticket_id: ticketId,
          title: "Ticket investigation",
          created_at: timestamp(),
          updated_at: timestamp(),
        },
      };
    }
    const ticketConversationMatch = tail.match(
      /^conversations\/([^/]+)(?:\/(messages))?$/,
    );
    if (ticketConversationMatch) {
      const conversationId = ticketConversationMatch[1];
      if (method === "GET")
        return {
          data: {
            id: conversationId,
            ticket_id: ticketId,
            title: "Ticket investigation",
            messages: clone(ticketConversations.get(conversationId) ?? []),
          },
        };
      if (method === "PATCH")
        return {
          data: {
            id: conversationId,
            ticket_id: ticketId,
            title: body.title ?? "Ticket investigation",
            messages: clone(ticketConversations.get(conversationId) ?? []),
          },
        };
      if (method === "DELETE") {
        ticketConversations.set(conversationId, []);
        return { data: null, status: 204 };
      }
    }
  }

  // Knowledge files: upload/ingest/delete are local fixture operations.
  if (url === "/files" && method === "GET") return { data: clone(files) };
  if (url === "/files" && method === "POST") {
    const file = {
      id: makeId("demo-file"),
      original_filename: body.filename ?? "Demo knowledge source.pdf",
      extension: "pdf",
      content_type: "application/pdf",
      size_bytes: 124_000,
      file_role: "workspace_document",
      artifact_type: "document",
      metadata: { pages: 4 },
      ingestion_status: "completed",
      ingestion_progress: 100,
      ingestion_stage: "indexed",
      ingestion_error: null,
      created_at: timestamp(),
      updated_at: timestamp(),
      download_url: null,
    };
    files.unshift(file);
    return { data: clone(file) };
  }
  if (url === "/files/ingest-url" && method === "POST") {
    const file = {
      id: makeId("demo-file"),
      original_filename: String(body.url ?? "Imported web source"),
      extension: "url",
      content_type: "text/html",
      size_bytes: 0,
      file_role: "workspace_document",
      artifact_type: "url",
      metadata: { source_url: body.url },
      ingestion_status: "completed",
      ingestion_progress: 100,
      ingestion_stage: "indexed",
      ingestion_error: null,
      created_at: timestamp(),
      updated_at: timestamp(),
      download_url: null,
    };
    files.unshift(file);
    return { data: clone(file) };
  }
  const fileMatch = url.match(
    /^\/files\/([^/]+)(?:\/(ingest|extraction|download))?$/,
  );
  if (fileMatch) {
    const file = files.find((item) => item.id === fileMatch[1]) ?? files[0];
    const action = fileMatch[2];
    if (!action && method === "GET") return { data: clone(file) };
    if (!action && method === "DELETE") {
      const index = files.findIndex((item) => item.id === fileMatch[1]);
      if (index >= 0) files.splice(index, 1);
      return { data: null, status: 204 };
    }
    if (action === "ingest" && method === "POST") {
      file.ingestion_status = "completed";
      file.ingestion_progress = 100;
      file.ingestion_stage = "indexed";
      file.updated_at = timestamp();
      return { data: { file: clone(file), status: "completed" } };
    }
    if (action === "extraction")
      return {
        data: {
          file_id: file.id,
          status: "completed",
          extracted_text: `Sample extracted content from ${file.original_filename}. This content is provided for the Support Copilot demonstration.`,
          chunks: [
            {
              index: 0,
              text: "Verify the customer's workspace and subscription status before changing account access.",
              metadata: { page: 1 },
            },
          ],
        },
      };
    if (action === "download")
      return {
        data: new Blob([`Demo document: ${file.original_filename}`], {
          type: file.content_type,
        }),
        status: 200,
        headers: { "content-type": file.content_type },
      };
  }

  // Connectors and Composio-backed tool catalog.
  if (url === "/connectors" && method === "GET")
    return { data: clone(connectors) };
  if (url === "/connectors/connections" && method === "GET")
    return { data: { connections: clone(connections) } };
  if (url === "/connectors/support-mailboxes" && method === "GET")
    return { data: clone(mailboxes) };
  if (url === "/connectors/support-mailboxes" && method === "POST") {
    const mailbox = {
      id: makeId("demo-mailbox"),
      support_email: String(
        body.support_email ?? "support@example.com",
      ).toLowerCase(),
      subject_keywords: body.subject_keywords ?? ["support"],
      batch_size: body.batch_size ?? 15,
      is_enabled: body.is_enabled ?? true,
      created_at: timestamp(),
      updated_at: timestamp(),
    };
    mailboxes.unshift(mailbox);
    return { data: clone(mailbox) };
  }
  const mailboxMatch = url.match(/^\/connectors\/support-mailboxes\/([^/]+)$/);
  if (mailboxMatch) {
    const mailbox = mailboxes.find((item) => item.id === mailboxMatch[1]);
    if (method === "PATCH" && mailbox) {
      Object.assign(mailbox, body, { updated_at: timestamp() });
      return { data: clone(mailbox) };
    }
    if (method === "DELETE") {
      const index = mailboxes.findIndex((item) => item.id === mailboxMatch[1]);
      if (index >= 0) mailboxes.splice(index, 1);
      return { data: null, status: 204 };
    }
  }
  const connectMatch = url.match(/^\/connectors\/([^/]+)\/connect$/);
  if (connectMatch && method === "POST") {
    const provider = connectMatch[1];
    const id = makeId(`demo-connection-${provider}`);
    const connection = {
      id,
      provider,
      purpose: body.purpose ?? "general",
      display_name: body.display_name ?? `${provider} demo account`,
      status: "connected",
      support_mailbox_id: body.support_mailbox_id ?? null,
      created_at: timestamp(),
      updated_at: timestamp(),
      last_email_sync_at: null,
    };
    connections.unshift(connection);
    return {
      data: {
        connection_id: id,
        redirect_url: `https://example.com/?demo_authorization=true&provider=${encodeURIComponent(provider)}`,
        status: "connected",
      },
    };
  }
  const connectionStatusMatch = url.match(
    /^\/connectors\/connections\/([^/]+)\/status$/,
  );
  if (connectionStatusMatch && method === "GET")
    return {
      data: clone(
        connections.find((item) => item.id === connectionStatusMatch[1]) ??
          connections[0],
      ),
    };
  const connectionMatch = url.match(/^\/connectors\/connections\/([^/]+)$/);
  if (connectionMatch && method === "DELETE") {
    const connection = connections.find(
      (item) => item.id === connectionMatch[1],
    );
    if (connection) {
      connection.status = "disconnected";
      connection.updated_at = timestamp();
    }
    return {
      data: {
        message:
          "Demo connection disconnected. No provider account was changed.",
      },
    };
  }

  // Integration API credentials.
  if (url === "/integrations/credentials" && method === "GET")
    return { data: clone(credentials) };
  if (url === "/integrations/credentials" && method === "POST") {
    const credential = {
      id: makeId("demo-credential"),
      name: body.name ?? "Demo API client",
      client_id: `sc_demo_${makeId("client")}`,
      status: "active",
      created_at: timestamp(),
      revoked_at: null,
      last_used_at: null,
      client_secret: `demo_secret_${makeId("secret")}`,
      signing_instructions:
        "Demo credentials are illustrative and cannot authenticate API requests.",
    };
    credentials.unshift(credential);
    return { data: clone(credential) };
  }
  const credentialMatch = url.match(
    /^\/integrations\/credentials\/([^/]+)(?:\/(rotate))?$/,
  );
  if (credentialMatch) {
    const credential = credentials.find(
      (item) => item.id === credentialMatch[1],
    );
    if (credentialMatch[2] === "rotate" && method === "POST") {
      const rotated = {
        ...credential,
        client_id: `sc_demo_${makeId("client")}`,
        client_secret: `demo_secret_${makeId("secret")}`,
        created_at: timestamp(),
        status: "active",
        revoked_at: null,
        signing_instructions:
          "Demo credentials cannot authenticate API requests.",
      };
      if (credential) Object.assign(credential, rotated);
      return { data: rotated };
    }
    if (!credentialMatch[2] && method === "DELETE") {
      if (credential) {
        credential.status = "revoked";
        credential.revoked_at = timestamp();
      }
      return { data: null, status: 204 };
    }
  }

  // Ticket assistant pending approvals.
  if (url === "/pending-actions" && method === "GET")
    return {
      data: clone(
        pendingActions
          .filter((item) => !params.status || item.status === params.status)
          .filter(
            (item) =>
              !params.ticket_conversation_id ||
              item.ticket_conversation_id === params.ticket_conversation_id,
          )
          .slice(0, Number(params.limit ?? 50)),
      ),
    };
  const pendingMatch = url.match(
    /^\/pending-actions\/([^/]+)\/(approve|deny|revise)$/,
  );
  if (pendingMatch) {
    const action = pendingActions.find((item) => item.id === pendingMatch[1]);
    if (!action) return { data: null, status: 404 };
    if (pendingMatch[2] === "revise" && method === "PATCH") {
      Object.assign(action, {
        arguments: body.arguments ?? {},
        arguments_sha256: stableHash(body.arguments ?? {}),
        status: "pending_approval",
      });
      return { data: clone(action) };
    }
    if (pendingMatch[2] === "approve" && method === "POST") {
      action.status = "executed";
      action.approved_at = timestamp();
      action.executed_at = timestamp();
      action.result = {
        successful: true,
        success: true,
        simulated: true,
        message:
          "Action completed in the demo environment. No external service was contacted.",
      };
      const assistantMessage = createAssistantToolMessage(
        action,
        action.ticket_conversation_id ??
          action.conversation_id ??
          "demo-conversation",
      );
      assistantMessage.content = `The ${action.tool_name.replaceAll("_", " ").toLowerCase()} action was approved and completed successfully in this demo.`;
      assistantMessage.tool_selection.status = "executed";
      return {
        data: {
          action: clone(action),
          message: assistantMessage.content,
          assistant_message: assistantMessage,
        },
      };
    }
    if (pendingMatch[2] === "deny" && method === "POST") {
      action.status = "denied";
      action.denied_at = timestamp();
      const assistantMessage = createAssistantToolMessage(
        action,
        action.ticket_conversation_id ??
          action.conversation_id ??
          "demo-conversation",
      );
      assistantMessage.content = `The ${action.tool_name.replaceAll("_", " ").toLowerCase()} action was rejected. No external action was performed.`;
      assistantMessage.tool_selection.status = "denied";
      return {
        data: {
          action: clone(action),
          message: assistantMessage.content,
          assistant_message: assistantMessage,
        },
      };
    }
  }

  // Automations: rule CRUD, execution decisions and workflow run history.
  if (url === "/automations/actions" || url === "/automations/ticket-actions") {
    const provider = getProvider(String(params.connection_id ?? ""));
    const actions = (actionsByProvider[provider] ?? [])
      .map(toAction)
      .filter((action) =>
        url.endsWith("ticket-actions")
          ? action.ticket_assistant
          : action.access === "write",
      );
    return { data: { provider, actions } };
  }
  if (url === "/automations/channels")
    return {
      data: {
        channels: [
          { id: "C_SUPPORT", name: "support" },
          { id: "C_ESCALATIONS", name: "support-escalations" },
        ],
      },
    };
  if (url === "/automations/hubspot/tickets")
    return {
      data: {
        items: [
          {
            id: "HS-1042",
            subject: "Workspace upgrade access",
            description: "Customer cannot access upgraded plan.",
            priority: "HIGH",
            stage: "Open",
            pipeline: "Support",
          },
          {
            id: "HS-1038",
            subject: "Webhook delivery delay",
            description: "Events are delayed.",
            priority: "MEDIUM",
            stage: "In progress",
            pipeline: "Support",
          },
        ],
      },
    };
  if (url === "/automations/rules" && method === "GET")
    return {
      data: {
        items: clone(rules),
        supported_events: [
          "ticket_created",
          "ticket_urgent",
          "ticket_escalated",
          "ticket_resolved",
        ],
      },
    };
  if (url === "/automations/rules" && method === "POST") {
    const rule = {
      ...body,
      id: makeId("demo-rule"),
      created_at: timestamp(),
      updated_at: timestamp(),
    };
    rules.unshift(rule);
    return { data: clone(rule) };
  }
  const ruleMatch = url.match(/^\/automations\/rules\/([^/]+)$/);
  if (ruleMatch) {
    const index = rules.findIndex((rule) => rule.id === ruleMatch[1]);
    const rule = rules[index];
    if (method === "GET") return { data: clone(rule ?? null) };
    if (method === "PATCH" && rule) {
      Object.assign(rule, body, { updated_at: timestamp() });
      return { data: clone(rule) };
    }
    if (method === "DELETE") {
      if (index >= 0) rules.splice(index, 1);
      return { data: null, status: 204 };
    }
  }
  if (url === "/automations/executions" && method === "GET")
    return { data: { items: clone(executions), total: executions.length } };
  const automationExecutionMatch = url.match(
    /^\/automations\/executions\/([^/]+)\/(approve|deny|retry)$/,
  );
  if (automationExecutionMatch) {
    const execution = executions.find(
      (item) => item.id === automationExecutionMatch[1],
    );
    if (!execution) return { data: null, status: 404 };
    const action = automationExecutionMatch[2];
    if (action === "approve") {
      execution.status = "completed";
      execution.decision = "approved";
      execution.detail = "Execution approved and completed in demo mode.";
      execution.result = { simulated: true, successful: true };
    }
    if (action === "deny") {
      execution.status = "cancelled";
      execution.decision = "denied";
      execution.detail = "Execution denied. No external action was performed.";
    }
    if (action === "retry") {
      execution.status = "completed";
      execution.attempt_count = (execution.attempt_count ?? 1) + 1;
      execution.detail = "Retry completed in demo mode.";
    }
    return { data: clone(execution) };
  }
  if (url === "/automations/runs" && method === "GET") {
    const page = paginate(
      workflowRuns.filter(
        (run) => !params.status || run.status === params.status,
      ),
      params,
    );
    return {
      data: {
        items: page.items,
        total: page.total,
        limit: page.pagination.limit,
        offset: page.pagination.offset,
      },
    };
  }
  const runMatch = url.match(/^\/automations\/runs\/([^/]+)$/);
  if (runMatch && method === "GET")
    return {
      data: clone(
        workflowRuns.find((run) => run.id === runMatch[1]) ?? workflowRuns[0],
      ),
    };

  // Insights endpoints retain the same response shape and period controls.
  if (url === "/insights/overview")
    return {
      data: {
        ...clone(insights),
        period_days: Number(params.period_days ?? 30),
        comparison_period_days: Number(params.period_days ?? 30),
      },
    };
  if (url === "/insights/generate" && method === "POST") {
    insights.ai_insights.status = "available";
    insights.ai_insights.generated_at = timestamp();
    insights.ai_insights.refresh_queued = false;
    return { data: clone(insights.ai_insights.result) };
  }

  // General workspace chat endpoints.
  if (url === "/conversations" && method === "GET") {
    const page = paginate(
      [...conversations.entries()].map(([id, messages]) => ({
        id,
        title: messages[0]?.content?.slice(0, 48) ?? "Workspace conversation",
        created_at: messages[0]?.created_at ?? timestamp(),
        updated_at: messages.at(-1)?.created_at ?? timestamp(),
      })),
      params,
    );
    return { data: page.items, pagination: page.pagination };
  }
  if (url === "/conversations" && method === "POST") {
    const id = makeId("demo-conversation");
    conversations.set(id, []);
    return {
      data: {
        id,
        title: body.title ?? "New conversation",
        created_at: timestamp(),
        updated_at: timestamp(),
      },
    };
  }
  const conversationMatch = url.match(
    /^\/conversations\/([^/]+)(?:\/(messages|files|executions(?:\/([^/]+))?))?$/,
  );
  if (conversationMatch) {
    const id = conversationMatch[1];
    const sub = conversationMatch[2] ?? "";
    const messages = conversations.get(id) ?? [];
    if (!sub && method === "GET")
      return {
        data: {
          id,
          title: "Workspace conversation",
          created_at: messages[0]?.created_at ?? timestamp(),
          updated_at: messages.at(-1)?.created_at ?? timestamp(),
          messages: clone(messages),
        },
      };
    if (!sub && method === "PATCH")
      return {
        data: {
          id,
          title: body.title ?? "Workspace conversation",
          created_at: timestamp(),
          updated_at: timestamp(),
        },
      };
    if (!sub && method === "DELETE") {
      conversations.delete(id);
      return { data: null, status: 204 };
    }
    if (sub === "messages" && method === "GET") {
      const page = paginate(messages, params);
      return { data: page.items, pagination: page.pagination };
    }
    if (sub === "messages" && method === "POST") {
      const userMessage = {
        id: makeId("demo-message"),
        conversation_id: id,
        role: "user",
        content: body.content ?? "",
        created_at: timestamp(),
        tool_selection: body.selected_action_name
          ? {
              connection_id: body.selected_connection_id,
              action_name: body.selected_action_name,
            }
          : null,
        files: [],
      };
      messages.push(userMessage);
      const executionId = makeId("demo-chat-execution");
      const provider = providerFromAction(
        String(body.selected_action_name ?? ""),
      );
      const assistantMessage = {
        id: makeId("demo-message"),
        conversation_id: id,
        role: "assistant",
        content: body.selected_action_name
          ? `I ran ${String(body.selected_action_name).replaceAll("_", " ").toLowerCase()} against the sample workspace and prepared the result for review.`
          : "I reviewed the sample workspace information and found the relevant support guidance. Here is the recommended next step.",
        created_at: timestamp(),
        tool_selection: null,
        artifacts: [],
      };
      messages.push(assistantMessage);
      chatExecutions.set(executionId, {
        execution_id: executionId,
        conversation_id: id,
        status: "completed",
        user_message: userMessage,
        assistant_message: assistantMessage,
        citations: [
          {
            source: "Workspace Knowledge Base",
            title: "Support response guidelines",
            citation: "KB-GEN-001",
            score: 0.94,
            retrieval_method: "hybrid",
          },
        ],
        execution: {
          supervisor: { route: "knowledge_agent" },
          simulated: true,
        },
        error: null,
        created_at: timestamp(),
        started_at: timestamp(),
        completed_at: timestamp(),
      });
      return {
        data: {
          execution_id: executionId,
          conversation_id: id,
          status: "queued",
          user_message: userMessage,
          created_at: timestamp(),
        },
      };
    }
    if (sub === "files" && method === "GET") return { data: [] };
    if (sub === "executions" && method === "GET")
      return {
        data: {
          items: [...chatExecutions.values()].filter(
            (item) => item.conversation_id === id,
          ),
          total: [...chatExecutions.values()].filter(
            (item) => item.conversation_id === id,
          ).length,
        },
      };
    if (sub.startsWith("executions/") && method === "GET")
      return {
        data: clone(
          chatExecutions.get(sub.split("/")[1]) ??
            [...chatExecutions.values()].find(
              (item) => item.conversation_id === id,
            ),
        ),
      };
  }

  // Usage limits consumed by the existing settings/session UI.
  if (url === "/usage-limits/me" || url === "/admin/usage-limits/me")
    return {
      data: {
        user: demoUser,
        unlimited_access: false,
        limits: {
          workspace_documents: 20,
          tickets_per_day: 100,
          chat_messages_per_day: 100,
          automation_rules: 10,
        },
        usage: {
          workspace_documents: files.length,
          tickets_per_day: 18,
          chat_messages_per_day: 12,
          automation_rules: rules.length,
        },
        limit_overrides: {},
        note: "Illustrative demo usage.",
      },
    };
  if (url.startsWith("/admin/")) return { data: {} };
  if (url === "/health") return { data: { status: "ok", mode: "demo" } };

  // Never allow an unrecognized mutation to fall through to the real backend.
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS")
    return {
      data: {
        message:
          "Demo mode: this operation was simulated. No production data or external service was changed.",
        simulated: true,
      },
    };
  return { data: {} };
}

export const demoAxiosAdapter: AxiosAdapter = async (
  config: InternalAxiosRequestConfig,
): Promise<AxiosResponse> => {
  const result = responseFor(config);
  const status = result.status ?? 200;
  const responseData =
    result.data === null
      ? null
      : config.responseType === "blob" || config.responseType === "arraybuffer"
        ? result.data
        : envelope(result.data, result.pagination);
  return {
    data: responseData,
    status,
    statusText: status === 204 ? "No Content" : "OK",
    headers: (result.headers ?? {}) as AxiosResponse["headers"],
    config,
    request: {},
  };
};
