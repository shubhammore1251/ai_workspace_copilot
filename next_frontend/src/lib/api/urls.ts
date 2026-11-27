const id = (value: string) => encodeURIComponent(value);

export const API_URLS = {
  auth: {
    register: "/auth/register",
    verifyEmail: "/auth/verify-email",
    resendVerification: "/auth/resend-verification",
    forgotPassword: "/auth/forgot-password",
    resetPassword: "/auth/reset-password",
    routeAccess: "/auth/route-access",
    verifyPasswordReset: "/auth/verify-password-reset",
    session: "/auth/session",
    login: "/auth/login",
    logout: "/auth/logout",
    me: "/auth/me",
    csrf: "/auth/csrf",
    sessions: "/auth/sessions",
    revokeSession: (sessionId: string) => `/auth/sessions/${id(sessionId)}`,
  },
  conversations: {
    list: "/conversations",
    create: "/conversations",
    detail: (conversationId: string) => `/conversations/${id(conversationId)}`,
    files: (conversationId: string) =>
      `/conversations/${id(conversationId)}/files`,
    messages: (conversationId: string) =>
      `/conversations/${id(conversationId)}/messages`,
    executions: (conversationId: string) =>
      `/conversations/${id(conversationId)}/executions`,
    execution: (conversationId: string, executionId: string) =>
      `/conversations/${id(conversationId)}/executions/${id(executionId)}`,
  },
  onboarding: {
    status: "/onboarding/status",
    complete: "/onboarding/complete",
    skip: "/onboarding/skip",
    debugToken: "/onboarding/debug-token",
    debugAccess: "/onboarding/debug-access",
  },
  files: {
    list: "/files",
    upload: "/files",
    ingestUrl: "/files/ingest-url",
    detail: (fileId: string) => `/files/${id(fileId)}`,
    ingest: (fileId: string) => `/files/${id(fileId)}/ingest`,
    extraction: (fileId: string) => `/files/${id(fileId)}/extraction`,
    download: (fileId: string) => `/files/${id(fileId)}/download`,
  },
  tickets: {
    list: "/tickets",
    summary: "/tickets/summary",
    syncHubSpot: "/tickets/sync/hubspot",
    lookup: "/tickets/lookup",
    intelligence: (ticketId: string) => `/tickets/${id(ticketId)}/intelligence`,
    chat: (ticketId: string) => `/tickets/${id(ticketId)}/chat`,
    chatAction: (ticketId: string) => `/tickets/${id(ticketId)}/chat/actions`,
    chatExecution: (ticketId: string, executionId: string) =>
      `/tickets/${id(ticketId)}/chat/executions/${id(executionId)}`,
    retryChatExecution: (ticketId: string, executionId: string) =>
      `/tickets/${id(ticketId)}/chat/executions/${id(executionId)}/retry`,
    conversations: (ticketId: string) =>
      `/tickets/${id(ticketId)}/conversations`,
    conversation: (ticketId: string, conversationId: string) =>
      `/tickets/${id(ticketId)}/conversations/${id(conversationId)}`,
    create: "/tickets",
    detail: (ticketId: string) => `/tickets/${id(ticketId)}`,
    resolve: (ticketId: string) => `/tickets/${id(ticketId)}/resolve`,
    review: (ticketId: string) => `/tickets/${id(ticketId)}/review`,
    send: (ticketId: string) => `/tickets/${id(ticketId)}/send`,
  },
  connectors: {
    list: "/connectors",
    connect: (provider: string) => `/connectors/${id(provider)}/connect`,
    connections: "/connectors/connections",
    connectionStatus: (connectionId: string) =>
      `/connectors/connections/${id(connectionId)}/status`,
    disconnect: (connectionId: string) =>
      `/connectors/connections/${id(connectionId)}`,
    supportMailboxes: "/connectors/support-mailboxes",
    supportMailbox: (mailboxId: string) =>
      `/connectors/support-mailboxes/${id(mailboxId)}`,
  },
  integrations: {
    credentials: "/integrations/credentials",
    rotateCredential: (credentialId: string) =>
      `/integrations/credentials/${id(credentialId)}/rotate`,
    revokeCredential: (credentialId: string) =>
      `/integrations/credentials/${id(credentialId)}`,
    inboundTicketApi: "/integrations/webhooks/tickets",
  },
  pendingActions: {
    list: "/pending-actions",
    approve: (actionId: string) => `/pending-actions/${id(actionId)}/approve`,
    revise: (actionId: string) => `/pending-actions/${id(actionId)}/revise`,
    deny: (actionId: string) => `/pending-actions/${id(actionId)}/deny`,
  },
  automations: {
    actions: "/automations/actions",
    ticketActions: "/automations/ticket-actions",
    hubspotTickets: "/automations/hubspot/tickets",
    channels: "/automations/channels",
    rules: "/automations/rules",
    rule: (ruleId: string) => `/automations/rules/${id(ruleId)}`,
    executions: "/automations/executions",
    approveExecution: (executionId: string) =>
      `/automations/executions/${id(executionId)}/approve`,
    denyExecution: (executionId: string) =>
      `/automations/executions/${id(executionId)}/deny`,
    retryExecution: (executionId: string) =>
      `/automations/executions/${id(executionId)}/retry`,
    runs: "/automations/runs",
    run: (runId: string) => `/automations/runs/${id(runId)}`,
  },
  dashboard: {
    summary: "/dashboard/summary",
    recentTickets: "/dashboard/recent-tickets",
    aiActivity: "/dashboard/ai-activity",
  },
  insights: { overview: "/insights/overview", generate: "/insights/generate" },
  health: "/health",
} as const;
