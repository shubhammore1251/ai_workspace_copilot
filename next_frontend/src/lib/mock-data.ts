/**
 * Single isolated mock-data module for the prototype.
 * Every value here is DEMO DATA. Replace with FastAPI responses when integrating.
 */

export type TicketStatus =
  | "Open"
  | "Awaiting review"
  | "Escalated"
  | "Resolved"
  | "Rejected"
  | "Approved for manual send"
  | "Awaiting customer"
  | "Spam"
  | "Possible duplicate";
export type Priority = "Urgent" | "High" | "Medium" | "Low";
export type Source =
  | "Webhook"
  | "Email inbox"
  | "Portal"
  | "Slack"
  | "Teams"
  | "API"
  | "HubSpot";
export type Category =
  | "Reporting"
  | "Billing"
  | "Data sync"
  | "Account access"
  | "Integrations"
  | "General"
  | "Shipping"
  | "Order"
  | "Bug"
  | "How-to";

export interface RetrievedPassage {
  document: string;
  excerpt: string;
  reference: string;
  score: number;
}

export interface Ticket {
  id: string;
  subject: string;
  customer: string;
  email: string;
  company: string;
  category: Category;
  priority: Priority;
  status: TicketStatus;
  source: Source;
  received: string;
  message: string;
  triage: { confidence?: number; signals: string[]; recommendedAction: string };
  history: { subject: string; date: string; status: string }[];
  draft: string;
  draftStatus: "Generated" | "Fallback" | "Not generated";
  reviewStatus:
    | "Pending review"
    | "Approved for manual send"
    | "Rejected"
    | "Escalated";
  passages: RetrievedPassage[];
}

export const currentUser = {
  name: "Maya Patel",
  first: "Maya",
  role: "Support Lead",
  initials: "MP",
};
export const workspaces = ["Northwind Analytics", "Northwind Sandbox"];

export const tickets: Ticket[] = [
  {
    id: "TCK-1042",
    subject: "Unable to export my monthly report",
    customer: "Daniel Okafor",
    email: "daniel@brightlane.io",
    company: "Brightlane",
    category: "Reporting",
    priority: "Urgent",
    status: "Awaiting review",
    source: "Webhook",
    received: "4m ago",
    message:
      "Hi team, every time I try to export the October monthly report as CSV the download spins and then fails with 'Export timed out'. Our board meeting is tomorrow morning and I need this data. Can you help urgently?",
    triage: {
      confidence: 0.92,
      signals: [
        "Mentions export failure",
        "Time-sensitive deadline",
        "Error message quoted",
      ],
      recommendedAction:
        "Share large-export workaround and escalate to engineering if it persists.",
    },
    history: [
      {
        subject: "Question about scheduled reports",
        date: "Sep 12",
        status: "Resolved",
      },
      { subject: "Adding a new team seat", date: "Jul 03", status: "Resolved" },
    ],
    draft:
      "Hi Daniel,\n\nThanks for flagging this, and sorry for the trouble ahead of your board meeting. Exports covering more than 50,000 rows can exceed the in-browser time limit. You can work around this by choosing Reports → Export → \"Email me the file\", which generates the CSV in the background and sends a download link within a few minutes.\n\nIf that doesn't work, reply here and we'll escalate it to our engineering team right away.\n\nBest,\nMaya",
    draftStatus: "Generated",
    reviewStatus: "Pending review",
    passages: [
      {
        document: "Export Troubleshooting Guide.pdf",
        excerpt:
          "Exports larger than 50,000 rows may time out in the browser. Use the background export option, which emails a download link once the file is ready.",
        reference: "Section 2.1, page 4",
        score: 0.89,
      },
      {
        document: "Reporting FAQ.md",
        excerpt:
          "Monthly reports can be exported as CSV or XLSX. Background exports are retained for 7 days.",
        reference: "Heading: Exporting reports",
        score: 0.81,
      },
      {
        document: "Escalation Policy.docx",
        excerpt:
          "Escalate to engineering when a documented workaround fails for a customer on a paid plan.",
        reference: "Section 3, page 2",
        score: 0.74,
      },
    ],
  },
  {
    id: "TCK-1041",
    subject: "Invoice shows the wrong company address",
    customer: "Priya Raman",
    email: "priya@helixlabs.com",
    company: "Helix Labs",
    category: "Billing",
    priority: "Medium",
    status: "Open",
    source: "Email inbox",
    received: "18m ago",
    message:
      "Our latest invoice lists our old office address. We moved in August. Can you reissue the invoice with 210 Market St, Suite 400?",
    triage: {
      confidence: 0.88,
      signals: ["Billing document", "Address change request"],
      recommendedAction: "Update billing address and reissue invoice.",
    },
    history: [
      { subject: "Upgrade to annual plan", date: "Aug 21", status: "Resolved" },
    ],
    draft:
      "Hi Priya,\n\nThanks for letting us know. You can update the billing address under Settings → Billing → Company details; future invoices will reflect the change. I've noted your request to reissue the latest invoice and our billing team will follow up.\n\nBest,\nMaya",
    draftStatus: "Generated",
    reviewStatus: "Pending review",
    passages: [
      {
        document: "Billing Handbook.pdf",
        excerpt:
          "Customers can update their billing address in Settings → Billing. Reissuing past invoices requires a billing team member.",
        reference: "Page 7",
        score: 0.84,
      },
    ],
  },
  {
    id: "TCK-1040",
    subject: "Dashboard data has not updated today",
    customer: "Marco Silva",
    email: "marco@tidewater.co",
    company: "Tidewater",
    category: "Data sync",
    priority: "High",
    status: "Escalated",
    source: "Webhook",
    received: "42m ago",
    message:
      "Our main dashboard still shows yesterday's numbers. The last sync timestamp says 11:02 PM. Is there an outage?",
    triage: {
      confidence: 0.79,
      signals: ["Stale data", "Possible incident"],
      recommendedAction:
        "Check sync status page; escalate to on-call if stale > 6h.",
    },
    history: [],
    draft: "",
    draftStatus: "Not generated",
    reviewStatus: "Escalated",
    passages: [],
  },
  {
    id: "TCK-1039",
    subject: "Unable to reset my password",
    customer: "Aisha Bello",
    email: "aisha@quillstack.dev",
    company: "Quillstack",
    category: "Account access",
    priority: "Low",
    status: "Resolved",
    source: "Email inbox",
    received: "1h ago",
    message:
      "I'm not receiving the password reset email. I've checked my spam folder.",
    triage: {
      confidence: 0.95,
      signals: ["Password reset", "Email deliverability"],
      recommendedAction: "Verify email address and resend reset link.",
    },
    history: [
      { subject: "SSO setup question", date: "Jun 14", status: "Resolved" },
    ],
    draft:
      "Hi Aisha,\n\nSorry about that. Reset emails come from no-reply@northwind.app — please allow-list that address and request a new link. If it still doesn't arrive within 10 minutes, let us know and we'll verify the address on your account.\n\nBest,\nMaya",
    draftStatus: "Generated",
    reviewStatus: "Approved for manual send",
    passages: [
      {
        document: "Account Access Guide.md",
        excerpt:
          "Password reset emails are sent from no-reply@northwind.app and expire after 30 minutes.",
        reference: "Heading: Resetting passwords",
        score: 0.91,
      },
    ],
  },
  {
    id: "TCK-1038",
    subject: "Scheduled report arrives with empty charts",
    customer: "Lena Fischer",
    email: "lena@orbitly.eu",
    company: "Orbitly",
    category: "Reporting",
    priority: "Medium",
    status: "Open",
    source: "Webhook",
    received: "2h ago",
    message: "Our weekly scheduled PDF report shows empty charts since Monday.",
    triage: {
      confidence: 0.71,
      signals: ["Scheduled report", "Rendering issue"],
      recommendedAction: "Ask for report ID and check filter date ranges.",
    },
    history: [],
    draft: "",
    draftStatus: "Fallback",
    reviewStatus: "Pending review",
    passages: [],
  },
  {
    id: "TCK-1037",
    subject: "Question about API rate limits",
    customer: "Tom Becker",
    email: "tom@fernway.com",
    company: "Fernway",
    category: "Integrations",
    priority: "Low",
    status: "Rejected",
    source: "Email inbox",
    received: "3h ago",
    message:
      "What are the rate limits for the reporting API on the Growth plan?",
    triage: {
      confidence: 0.86,
      signals: ["API question", "Plan-specific"],
      recommendedAction: "Share rate-limit table for Growth plan.",
    },
    history: [],
    draft: "Hi Tom,\n\nThe Growth plan allows 600 requests per minute...",
    draftStatus: "Generated",
    reviewStatus: "Rejected",
    passages: [],
  },
  {
    id: "TCK-1036",
    subject: "Duplicate charge on credit card",
    customer: "Grace Liu",
    email: "grace@meridian.io",
    company: "Meridian",
    category: "Billing",
    priority: "High",
    status: "Awaiting review",
    source: "Webhook",
    received: "5h ago",
    message: "I was charged twice for the October subscription.",
    triage: {
      confidence: 0.9,
      signals: ["Payment issue", "Refund likely"],
      recommendedAction: "Verify charges and initiate refund per policy.",
    },
    history: [],
    draft:
      "Hi Grace,\n\nI'm sorry about the duplicate charge. Per our refund policy, duplicate payments are refunded within 5–7 business days...",
    draftStatus: "Generated",
    reviewStatus: "Pending review",
    passages: [
      {
        document: "Refund Policy.pdf",
        excerpt:
          "Duplicate charges are refunded in full within 5–7 business days.",
        reference: "Section 1",
        score: 0.93,
      },
    ],
  },
];

export const kpis = [
  {
    label: "Open tickets",
    value: "128",
    delta: "+12%",
    up: true,
    icon: "inbox",
  },
  {
    label: "Awaiting review",
    value: "24",
    delta: "-8%",
    up: false,
    icon: "review",
  },
  {
    label: "Resolved tickets",
    value: "342",
    delta: "+18%",
    up: true,
    icon: "resolved",
  },
  {
    label: "Avg. draft time",
    value: "38s",
    delta: "-6%",
    up: true,
    icon: "timer",
  },
] as const;

export const volume = [
  { day: "Mon", incoming: 210, resolved: 95 },
  { day: "Tue", incoming: 320, resolved: 235 },
  { day: "Wed", incoming: 290, resolved: 325 },
  { day: "Thu", incoming: 460, resolved: 335 },
  { day: "Fri", incoming: 455, resolved: 330 },
  { day: "Sat", incoming: 180, resolved: 105 },
  { day: "Sun", incoming: 125, resolved: 75 },
];

export const categories = [
  { name: "Reporting", count: 128, color: "var(--chart-1)" },
  { name: "Billing", count: 86, color: "var(--chart-3)" },
  { name: "Data sync", count: 64, color: "var(--chart-2)" },
  { name: "Account access", count: 52, color: "var(--chart-4)" },
  { name: "Integrations", count: 41, color: "var(--chart-5)" },
  { name: "General", count: 28, color: "var(--chart-6)" },
];

export const priorities = [
  { name: "Urgent", count: 18 },
  { name: "High", count: 54 },
  { name: "Medium", count: 142 },
  { name: "Low", count: 85 },
];

export type ActivityKind =
  | "received"
  | "triage"
  | "retrieval"
  | "draft"
  | "review"
  | "approved";
export const aiActivity: {
  kind: ActivityKind;
  title: string;
  detail: string;
  time: string;
}[] = [
  {
    kind: "received",
    title: "Ticket received from webhook",
    detail: "TCK-1042 · Brightlane",
    time: "4m ago",
  },
  {
    kind: "triage",
    title: "Triage completed",
    detail: "Category Reporting · Priority Urgent",
    time: "4m ago",
  },
  {
    kind: "retrieval",
    title: "Knowledge retrieval completed",
    detail: "3 relevant passages found",
    time: "3m ago",
  },
  {
    kind: "draft",
    title: "Suggested reply generated",
    detail: "Draft ready for TCK-1042",
    time: "3m ago",
  },
  {
    kind: "review",
    title: "Human review required",
    detail: "Assigned to Maya Patel",
    time: "3m ago",
  },
  {
    kind: "approved",
    title: "Reviewer approved an edited draft",
    detail: "TCK-1039 · approved for manual send",
    time: "1h ago",
  },
];

export type DocStatus = "Queued" | "Processing" | "Indexed" | "Failed";
export const documents: {
  id: string;
  name: string;
  type: string;
  uploaded: string;
  status: DocStatus;
  progress: number;
  chunks?: number;
  error?: string;
}[] = [
  {
    id: "d1",
    name: "Export Troubleshooting Guide.pdf",
    type: "PDF",
    uploaded: "Oct 24, 2026",
    status: "Indexed",
    progress: 100,
    chunks: 42,
  },
  {
    id: "d2",
    name: "Refund Policy.pdf",
    type: "PDF",
    uploaded: "Oct 22, 2026",
    status: "Indexed",
    progress: 100,
    chunks: 12,
  },
  {
    id: "d3",
    name: "Escalation Policy.docx",
    type: "DOCX",
    uploaded: "Oct 20, 2026",
    status: "Indexed",
    progress: 100,
    chunks: 18,
  },
  {
    id: "d4",
    name: "Reporting FAQ.md",
    type: "Markdown",
    uploaded: "Oct 26, 2026",
    status: "Processing",
    progress: 62,
  },
  {
    id: "d5",
    name: "Billing Handbook.pdf",
    type: "PDF",
    uploaded: "Oct 26, 2026",
    status: "Queued",
    progress: 0,
  },
  {
    id: "d6",
    name: "Legacy onboarding deck.pdf",
    type: "PDF",
    uploaded: "Oct 25, 2026",
    status: "Failed",
    progress: 30,
    error:
      "Text extraction failed: the file appears to be a scanned image without a text layer.",
  },
  {
    id: "d7",
    name: "help.northwind.app",
    type: "Help-center URL",
    uploaded: "Oct 18, 2026",
    status: "Indexed",
    progress: 100,
    chunks: 214,
  },
];

export const workflowRuns = [
  {
    id: "RUN-8812",
    ticket: "TCK-1042 · Unable to export my monthly report",
    started: "16:50",
    steps: [
      {
        name: "Ticket received",
        status: "completed",
        time: "16:50:02",
        detail: "Received via webhook endpoint /v1/tickets.",
      },
      {
        name: "Triage",
        status: "completed",
        time: "16:50:04",
        detail: "Category Reporting, priority Urgent, confidence 0.92.",
      },
      {
        name: "Knowledge retrieval",
        status: "completed",
        time: "16:50:06",
        detail: "3 passages retrieved from 3 documents.",
      },
      {
        name: "Draft generation",
        status: "completed",
        time: "16:50:11",
        detail: "Suggested reply generated from retrieved evidence.",
      },
      {
        name: "Human review",
        status: "awaiting",
        time: "—",
        detail: "Awaiting reviewer decision.",
      },
      {
        name: "Outcome recorded",
        status: "pending",
        time: "—",
        detail: "Will be recorded after review.",
      },
    ],
  },
  {
    id: "RUN-8809",
    ticket: "TCK-1040 · Dashboard data has not updated today",
    started: "16:12",
    steps: [
      {
        name: "Ticket received",
        status: "completed",
        time: "16:12:40",
        detail: "Received via webhook.",
      },
      {
        name: "Triage",
        status: "completed",
        time: "16:12:42",
        detail: "Category Data sync, priority High.",
      },
      {
        name: "Knowledge retrieval",
        status: "failed",
        time: "16:12:44",
        detail: "Retrieval service timed out after 5s.",
      },
      {
        name: "Draft generation",
        status: "skipped",
        time: "—",
        detail: "Skipped: no evidence available.",
      },
      {
        name: "Human review",
        status: "completed",
        time: "16:20:10",
        detail: "Reviewer escalated to engineering.",
      },
      {
        name: "Outcome recorded",
        status: "completed",
        time: "16:20:11",
        detail: "Outcome: Escalated.",
      },
    ],
  },
  {
    id: "RUN-8801",
    ticket: "TCK-1039 · Unable to reset my password",
    started: "15:48",
    steps: [
      {
        name: "Ticket received",
        status: "completed",
        time: "15:48:01",
        detail: "Fetched from connected inbox.",
      },
      {
        name: "Triage",
        status: "completed",
        time: "15:48:03",
        detail: "Category Account access, priority Low.",
      },
      {
        name: "Knowledge retrieval",
        status: "completed",
        time: "15:48:05",
        detail: "1 passage retrieved.",
      },
      {
        name: "Draft generation",
        status: "completed",
        time: "15:48:09",
        detail: "Suggested reply generated.",
      },
      {
        name: "Human review",
        status: "completed",
        time: "15:55:30",
        detail: "Edited and approved for manual send.",
      },
      {
        name: "Outcome recorded",
        status: "completed",
        time: "15:55:31",
        detail: "Outcome: Approved (edited).",
      },
    ],
  },
] as const;

export const reviewOutcomes = [
  { name: "Accepted", value: 46, color: "var(--chart-2)" },
  { name: "Edited", value: 31, color: "var(--chart-1)" },
  { name: "Rejected", value: 12, color: "var(--chart-6)" },
  { name: "Escalated", value: 11, color: "var(--chart-4)" },
];

export const latency = [
  { stage: "Triage", ms: 1800 },
  { stage: "Retrieval", ms: 2400 },
  { stage: "Draft", ms: 5200 },
];

export const team = [
  { name: "Maya Patel", email: "maya@northwind.app", role: "Admin" },
  { name: "Jonas Weber", email: "jonas@northwind.app", role: "Reviewer" },
  { name: "Sofia Alvarez", email: "sofia@northwind.app", role: "Agent" },
];

export const chatSeed = {
  question: "What is our refund policy?",
  answer:
    "Duplicate charges are refunded in full within 5–7 business days. For other refund requests, customers on monthly plans can request a prorated refund within 14 days of the charge; annual plans are eligible within 30 days.",
  sources: [
    {
      document: "Refund Policy.pdf",
      excerpt:
        "Duplicate charges are refunded in full within 5–7 business days.",
      reference: "Section 1",
    },
    {
      document: "Refund Policy.pdf",
      excerpt:
        "Monthly plans: prorated refund within 14 days. Annual plans: within 30 days.",
      reference: "Section 2",
    },
  ],
};
