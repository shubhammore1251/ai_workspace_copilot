/**
 * Provider-result normalization and display helpers for ticket chat.
 * These functions intentionally contain no React state or rendering logic.
 */
import { actionFieldLabel } from "@/components/tickets/ticket-chat-utils";

export function actionFieldValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.map(actionFieldValue).join(", ");
  if (typeof value === "object")
    return Object.entries(value as Record<string, unknown>)
      .map(([k, v]) => `${actionFieldLabel(k)}: ${actionFieldValue(v)}`)
      .join(" · ");
  return String(value);
}

function decodeBase64Url(value: string): string {
  const compact = value
    .replace(/\s+/g, "")
    .replace(/-/g, "+")
    .replace(/_/g, "/");
  if (!compact || !/^[A-Za-z0-9+/]*={0,2}$/.test(compact)) return "";

  try {
    const padded = compact + "=".repeat((4 - (compact.length % 4)) % 4);
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (character) =>
      character.charCodeAt(0),
    );
    const decoded = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
    const printable = [...decoded].filter(
      (character) =>
        character === "\n" ||
        character === "\r" ||
        character === "\t" ||
        character >= " ",
    ).length;
    return decoded && printable / Math.max(decoded.length, 1) > 0.85
      ? decoded
      : "";
  } catch {
    return "";
  }
}

function cleanEmailText(value: string): string {
  return value
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<br\s*\/?>/gi, " ")
    .replace(/<\/(p|div|tr|li|h[1-6])>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&#(\d+);/g, (_, code: string) =>
      String.fromCharCode(Number(code)),
    )
    .replace(/\s+/g, " ")
    .trim();
}

function decodeEmailText(value: string): string {
  // Plain strings are already decoded. Base64 is decoded only at Gmail MIME
  // `body.data` nodes, where the provider contract guarantees encoding.
  return cleanEmailText(value);
}

export function emailBodyText(value: unknown, depth = 0): string {
  if (depth > 10 || value == null) return "";
  if (typeof value === "string") {
    const compact = value.replace(/\s+/g, "");
    if (compact.length > 32 && /^[A-Za-z0-9+/_=-]+$/.test(compact)) {
      const decoded = decodeBase64Url(compact);
      // Composio sometimes returns the encoded body directly instead of the
      // Gmail MIME payload.body.data object. Decode only when the result looks
      // like readable prose or HTML, avoiding accidental decoding of IDs.
      if (decoded && /\s|<\/?[a-z][^>]*>/i.test(decoded)) {
        return cleanEmailText(decoded);
      }
    }
    return decodeEmailText(value);
  }
  if (Array.isArray(value)) {
    const extracted = value
      .map((item) => emailBodyText(item, depth + 1))
      .filter(Boolean);
    return extracted.join(" ");
  }
  if (typeof value !== "object") return "";

  const record = value as Record<string, unknown>;
  const mimeType = String(
    record.mimeType || record.mime_type || "",
  ).toLowerCase();
  const body =
    record.body && typeof record.body === "object"
      ? (record.body as Record<string, unknown>)
      : null;

  // Gmail API payload parts store their content as Base64URL in body.data.
  if (body && typeof body.data === "string") {
    const decoded = decodeBase64Url(body.data);
    if (decoded) return cleanEmailText(decoded);
  }
  if (
    typeof record.data === "string" &&
    (mimeType.startsWith("text/") || record.attachmentId)
  ) {
    const decoded = decodeBase64Url(record.data);
    if (decoded) return cleanEmailText(decoded);
  }

  const parts = Array.isArray(record.parts) ? record.parts : [];
  if (parts.length) {
    const plainParts = parts.filter(
      (part) =>
        !!part &&
        typeof part === "object" &&
        String(
          (part as Record<string, unknown>).mimeType || "",
        ).toLowerCase() === "text/plain",
    );
    const htmlParts = parts.filter(
      (part) =>
        !!part &&
        typeof part === "object" &&
        String(
          (part as Record<string, unknown>).mimeType || "",
        ).toLowerCase() === "text/html",
    );
    const otherParts = parts.filter(
      (part) => !plainParts.includes(part) && !htmlParts.includes(part),
    );
    for (const group of [plainParts, htmlParts, otherParts]) {
      const text = emailBodyText(group, depth + 1);
      if (text) return text;
    }
  }

  for (const key of [
    "textBody",
    "text_body",
    "plain",
    "text",
    "snippet",
    "summary",
    "ai_summary",
  ]) {
    if (typeof record[key] === "string" && record[key].trim()) {
      return cleanEmailText(record[key] as string);
    }
  }
  for (const key of ["payload", "body", "content", "data", "html", "value"]) {
    if (record[key] != null) {
      const text = emailBodyText(record[key], depth + 1);
      if (text) return text;
    }
  }
  return "";
}

export function createEmailSummary(value: string, maxLength = 260): string {
  const content = value
    .replace(/https?:\/\/\S+/gi, "")
    .replace(
      /\b(unsubscribe|manage preferences|view this email in your browser)\b[\s\S]*$/i,
      "",
    )
    .replace(
      /\b(on .*wrote:|-----original message-----|from: .*sent: .*to: .*subject:)[\s\S]*$/i,
      "",
    )
    .replace(/\s+/g, " ")
    .trim();
  if (!content) return "No readable email summary is available.";

  const sentences = content.match(/[^.!?]+[.!?]+(?:\s|$)/g) || [];
  const concise = sentences.slice(0, 2).join(" ").trim() || content;
  return concise.length > maxLength
    ? `${concise.slice(0, maxLength - 1).trimEnd()}…`
    : concise;
}

export function emailSummary(row: Record<string, unknown>): string {
  const explicitSummary = [row.ai_summary, row.summary, row.purpose, row.topic]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  if (explicitSummary) return createEmailSummary(explicitSummary, 220);

  const snippet = [row.snippet, row.preview, row.body_preview]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  if (snippet) return createEmailSummary(snippet, 220);

  const body = emailBodyText(
    row.body ?? row.textBody ?? row.text_body ?? row.payload ?? row.content,
  );
  return body
    ? createEmailSummary(body, 220)
    : "No readable email summary is available.";
}

export function slackMessageText(row: Record<string, unknown>): string {
  const candidates = [
    row.text,
    row.message,
    row.content,
    row.body,
    row.message_text,
  ];
  for (const candidate of candidates) {
    const text = emailBodyText(candidate);
    if (text) {
      return text
        .replace(/<@([A-Z0-9]+)>/g, "@$1")
        .replace(/<#([A-Z0-9]+)\|([^>]+)>/g, "#$2")
        .replace(/<((?:https?:\/\/)[^>|]+)(?:\|([^>]+))?>/g, "$2 ($1)")
        .replace(/\*([^*]+)\*/g, "$1")
        .replace(/_([^_]+)_/g, "$1")
        .replace(/~([^~]+)~/g, "$1")
        .replace(/\s+/g, " ")
        .trim();
    }
  }

  const blocks = row.blocks;
  if (Array.isArray(blocks)) {
    const text = blocks
      .map((block) => {
        if (!block || typeof block !== "object") return "";
        const record = block as Record<string, unknown>;
        return emailBodyText(record.text ?? record.elements ?? record.fields);
      })
      .filter(Boolean)
      .join(" ");
    if (text) return text;
  }
  return "";
}

export function slackMessageSummary(row: Record<string, unknown>): string {
  const explicit = [row.ai_summary, row.summary, row.preview, row.snippet]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  const content = explicit || slackMessageText(row);
  return content
    ? createEmailSummary(content, 180)
    : "No message preview is available.";
}

export function slackChannelSummary(row: Record<string, unknown>): string {
  const readText = (value: unknown): string => {
    if (typeof value === "string") return value.trim();
    if (!value || typeof value !== "object") return "";
    const record = value as Record<string, unknown>;
    for (const key of ["value", "text", "description", "purpose", "topic"]) {
      if (typeof record[key] === "string" && record[key].trim())
        return String(record[key]).trim();
    }
    return "";
  };

  const description =
    [
      readText(row.purpose),
      readText(row.description),
      readText(row.topic),
    ].find(Boolean) || "";
  return description
    ? createEmailSummary(description, 160)
    : "No channel description available.";
}

export function hubSpotRecordProperties(
  row: Record<string, unknown>,
): Record<string, unknown> {
  const properties = row.properties;
  return properties &&
    typeof properties === "object" &&
    !Array.isArray(properties)
    ? (properties as Record<string, unknown>)
    : row;
}

export function hubSpotText(record: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string" || typeof value === "number") {
      const text = String(value).trim();
      if (text) return text;
    }
  }
  return "";
}

export function hubSpotDisplayDate(value: string): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function structuredResultRows(
  value: unknown,
  depth = 0,
): Array<Record<string, unknown>> {
  if (depth > 5 || value == null) return [];
  if (Array.isArray(value))
    return value.filter(
      (v): v is Record<string, unknown> => !!v && typeof v === "object",
    );
  if (typeof value !== "object") return [];
  const record = value as Record<string, unknown>;
  for (const key of [
    "messages",
    "emails",
    "channels",
    "tickets",
    "contacts",
    "results",
    "items",
    "records",
    "objects",
  ]) {
    if (Array.isArray(record[key]))
      return (record[key] as unknown[]).filter(
        (v): v is Record<string, unknown> => !!v && typeof v === "object",
      );
  }
  for (const key of ["data", "response", "result", "output"]) {
    const rows = structuredResultRows(record[key], depth + 1);
    if (rows.length) return rows;
  }
  return [];
}
