"use client";

import { useState, type ReactNode } from "react";
import { Icon } from "@iconify/react";
import {
  Bot,
  Braces,
  CheckCircle2,
  ClipboardList,
  FileText,
  GitBranch,
  Globe,
  ListChecks,
  MessageSquare,
  Plug,
  Send,
  Sparkles,
  UserRoundCheck,
  Webhook,
  Zap,
  type LucideIcon,
} from "lucide-react";

type WorkflowKey = "ticket" | "chat" | "automation";
type LogoKey = keyof typeof serviceIcons;
type Tone = "trigger" | "agent" | "data" | "tool" | "human" | "logic";

const serviceIcons = {
  gmail: "logos:google-gmail",
  slack: "logos:slack-icon",
  hubspot: "logos:hubspot",
  postgresql: "logos:postgresql",
  redis: "logos:redis",
  qdrant: "simple-icons:qdrant",
  openai: "simple-icons:openai",
} as const;

const toneClasses: Record<Tone, string> = {
  trigger: "border-amber-400/70 text-amber-300",
  agent: "border-violet-400/70 text-violet-300",
  data: "border-sky-400/70 text-sky-300",
  tool: "border-emerald-400/70 text-emerald-300",
  human: "border-orange-400/70 text-orange-300",
  logic: "border-slate-400/70 text-slate-300",
};

type PortItem = {
  label: string;
  logo?: LogoKey;
  icon?: LucideIcon;
  tone?: Tone;
};
type NodeItem = {
  id: string;
  x: number;
  y: number;
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  logo?: LogoKey;
  tone: Tone;
  tag?: string;
  circle?: boolean;
  ports?: PortItem[];
};
type EdgeItem = {
  from: string;
  to: string;
  fromSide?: "left" | "right" | "top" | "bottom";
  toSide?: "left" | "right" | "top" | "bottom";
  label?: string;
  curve?: "straight" | "up" | "down";
  dashed?: boolean;
};
type NoteItem = {
  x: number;
  y: number;
  width: number;
  text: string;
  align?: "left" | "center";
};

function Logo({ name, size = 24 }: { name: LogoKey; size?: number }) {
  return (
    <Icon
      icon={serviceIcons[name]}
      width={size}
      height={size}
      color={name === "openai" ? "#f8fafc" : undefined}
      aria-hidden="true"
    />
  );
}

function NodeGlyph({ node, size = 30 }: { node: NodeItem; size?: number }) {
  if (node.logo) return <Logo name={node.logo} size={size} />;
  const Glyph = node.icon ?? Bot;
  return <Glyph size={size} strokeWidth={1.8} />;
}

function CanvasNode({ node }: { node: NodeItem }) {
  const color = toneClasses[node.tone];
  return (
    <div
      className="absolute z-10 flex w-[150px] -translate-x-1/2 flex-col items-center"
      style={{ left: node.x, top: node.y }}
    >
      <div
        className={`relative flex size-[76px] items-center justify-center border-2 bg-[#17191d] shadow-[0_8px_24px_rgba(0,0,0,.38)] ${node.circle ? "rounded-full" : "rounded-[17px]"} ${node.circle ? "border-slate-400/70" : color.split(" ")[0]}`}
      >
        <span className={node.circle ? "text-slate-100" : color.split(" ")[1]}>
          <NodeGlyph node={node} size={node.circle ? 30 : 32} />
        </span>
        {!node.circle && (
          <>
            <span className="absolute -left-[6px] top-1/2 size-2.5 -translate-y-1/2 rounded-full border border-slate-300/70 bg-[#b7bdc7]" />
            <span className="absolute -right-[6px] top-1/2 size-2.5 -translate-y-1/2 rounded-full border border-slate-300/70 bg-[#b7bdc7]" />
          </>
        )}
      </div>
      <div className="mt-2 w-[150px] bg-[#17191d]/95 px-1 text-center">
        <p className="text-[12px] font-semibold leading-4 text-slate-100">
          {node.title}
        </p>
        {node.subtitle && (
          <p className="mt-1 text-[10px] leading-[14px] text-slate-400">
            {node.subtitle}
          </p>
        )}
        {node.tag && (
          <span className="mt-1.5 inline-flex rounded-full border border-white/10 bg-[#202329] px-2 py-0.5 text-[9px] text-slate-400">
            {node.tag}
          </span>
        )}
      </div>
      {node.ports && (
        <>
          <svg
            className="pointer-events-none absolute left-1/2 top-[75px] z-0 -translate-x-1/2 overflow-visible"
            width={node.ports.length * 66 + (node.ports.length - 1) * 12}
            height="100"
            viewBox={`0 0 ${node.ports.length * 66 + (node.ports.length - 1) * 12} 100`}
            aria-hidden="true"
          >
            {node.ports.map((port, index) => {
              const groupWidth =
                node.ports!.length * 66 + (node.ports!.length - 1) * 12;
              const targetX = index * 78 + 33;
              return (
                <path
                  key={port.label}
                  d={`M ${groupWidth / 2} 0 C ${groupWidth / 2} 38 ${targetX} 55 ${targetX} 100`}
                  fill="none"
                  stroke="#788292"
                  strokeWidth="1.5"
                  strokeDasharray="5 6"
                />
              );
            })}
          </svg>
          <div className="absolute left-1/2 top-[174px] flex -translate-x-1/2 items-start gap-3">
            {node.ports.map((port) => {
              const PortIcon = port.icon;
              return (
                <div
                  key={port.label}
                  className="flex w-[66px] flex-col items-center text-center"
                >
                  <span
                    className={`flex size-[54px] items-center justify-center rounded-full border-2 border-slate-400/70 bg-[#171a20] ${port.tone ? toneClasses[port.tone].split(" ")[1] : "text-slate-200"} shadow-[0_0_0_5px_rgba(17,19,23,.7)]`}
                  >
                    {port.logo ? (
                      <Logo name={port.logo} size={25} />
                    ) : PortIcon ? (
                      <PortIcon size={23} strokeWidth={1.8} />
                    ) : null}
                  </span>
                  <span className="mt-2 text-[10px] leading-3 text-slate-300">
                    {port.label}
                  </span>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}

function edgePath(edge: EdgeItem, nodes: Record<string, NodeItem>) {
  const a = nodes[edge.from];
  const b = nodes[edge.to];
  const point = (
    node: NodeItem,
    side: EdgeItem["fromSide"] | EdgeItem["toSide"],
  ) => {
    switch (side ?? "right") {
      case "left":
        return { x: node.x - 38, y: node.y + 38 };
      case "top":
        return { x: node.x, y: node.y };
      case "bottom":
        return { x: node.x, y: node.y + 76 };
      default:
        return { x: node.x + 38, y: node.y + 38 };
    }
  };
  const p1 = point(a, edge.fromSide);
  const p2 = point(b, edge.toSide ?? "left");
  if (edge.curve === "up" || edge.curve === "down") {
    const bend = Math.max(55, Math.abs(p2.x - p1.x) * 0.42);
    const direction = edge.curve === "up" ? -1 : 1;
    return `M ${p1.x} ${p1.y} C ${p1.x + bend} ${p1.y + direction * 5}, ${p2.x - bend} ${p2.y + direction * 5}, ${p2.x} ${p2.y}`;
  }
  if (Math.abs(p1.y - p2.y) < 2) return `M ${p1.x} ${p1.y} H ${p2.x}`;
  const midX = (p1.x + p2.x) / 2;
  return `M ${p1.x} ${p1.y} C ${midX} ${p1.y}, ${midX} ${p2.y}, ${p2.x} ${p2.y}`;
}

function CanvasEdge({
  edge,
  nodes,
}: {
  edge: EdgeItem;
  nodes: Record<string, NodeItem>;
}) {
  const path = edgePath(edge, nodes);
  return (
    <g>
      <path
        d={path}
        fill="none"
        stroke={edge.dashed ? "#788292" : "#929aa7"}
        strokeWidth={edge.dashed ? 1.5 : 2}
        strokeDasharray={edge.dashed ? "5 6" : undefined}
        strokeLinecap="round"
      />
      {!edge.dashed && (
        <>
          <path
            d={path}
            fill="none"
            stroke="#60a5fa"
            strokeWidth="1.7"
            strokeDasharray="5 20"
            strokeLinecap="round"
            className="workflow-flow-line"
          />
          <circle r="3" fill="#38bdf8">
            <animateMotion dur="2.4s" repeatCount="indefinite" path={path} />
          </circle>
        </>
      )}
      {!edge.dashed &&
        (() => {
          const b = nodes[edge.to];
          const x = b.x - 38;
          const y = b.y + 38;
          return (
            <path
              d={`M ${x - 7} ${y - 5} L ${x} ${y} L ${x - 7} ${y + 5}`}
              fill="none"
              stroke="#c4cad3"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          );
        })()}
      {edge.label && (
        <text
          x={(nodes[edge.from].x + nodes[edge.to].x) / 2}
          y={(nodes[edge.from].y + nodes[edge.to].y) / 2 - 12}
          textAnchor="middle"
          fill="#aeb7c4"
          fontSize="11"
        >
          {edge.label}
        </text>
      )}
    </g>
  );
}

function CanvasNote({ x, y, width, text, align = "left" }: NoteItem) {
  return (
    <div
      className={`absolute z-20 rounded-md border border-white/10 bg-[#d4d5d7] px-5 py-3 font-mono text-[11px] font-semibold leading-4 text-[#24262a] shadow-sm ${align === "center" ? "text-center" : "text-left"}`}
      style={{ left: x, top: y, width }}
    >
      {text}
    </div>
  );
}

function CanvasShell({
  width,
  height,
  nodes,
  edges,
  notes = [],
  children,
}: {
  width: number;
  height: number;
  nodes: NodeItem[];
  edges: EdgeItem[];
  notes?: NoteItem[];
  children?: ReactNode;
}) {
  const [zoom, setZoom] = useState(100);
  const zoomClass = {
    75: "scale-75",
    90: "scale-90",
    100: "scale-100",
    110: "scale-110",
    125: "scale-125",
  }[zoom];
  const nodeMap = Object.fromEntries(
    nodes.map((node) => [node.id, node]),
  ) as Record<string, NodeItem>;
  return (
    <div className="relative max-h-[760px] overflow-auto overscroll-contain bg-[#17191d]">
      <div className="sticky top-3 z-40 ml-auto mr-3 mt-3 flex w-fit items-center gap-1 rounded-lg border border-white/15 bg-[#202226]/95 p-1 shadow-lg backdrop-blur">
        <button
          type="button"
          onClick={() => setZoom((v) => Math.max(75, v - 10))}
          disabled={zoom === 75}
          aria-label="Zoom out"
          className="flex size-7 items-center justify-center rounded text-sm text-slate-200 hover:bg-white/10 disabled:opacity-30"
        >
          −
        </button>
        <span className="min-w-10 text-center text-[10px] tabular-nums text-slate-300">
          {zoom}%
        </span>
        <button
          type="button"
          onClick={() => setZoom((v) => Math.min(125, v + 10))}
          disabled={zoom === 125}
          aria-label="Zoom in"
          className="flex size-7 items-center justify-center rounded text-sm text-slate-200 hover:bg-white/10 disabled:opacity-30"
        >
          +
        </button>
        <button
          type="button"
          onClick={() => setZoom(100)}
          className="rounded px-2 py-1 text-[9px] text-slate-400 hover:bg-white/10 hover:text-white"
        >
          Reset
        </button>
      </div>
      <div className="min-w-max p-8">
        <div
          className={`relative origin-top-left ${zoomClass}`}
          style={{ width, height }}
        >
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle,rgba(180,185,194,.18)_1px,transparent_1.2px)] bg-[size:19px_19px]" />
          <svg
            className="pointer-events-none absolute inset-0 z-[1] overflow-visible"
            width={width}
            height={height}
            viewBox={`0 0 ${width} ${height}`}
            aria-hidden="true"
          >
            {edges.map((edge, index) => (
              <CanvasEdge
                key={`${edge.from}-${edge.to}-${index}`}
                edge={edge}
                nodes={nodeMap}
              />
            ))}
          </svg>
          {notes.map((note) => (
            <CanvasNote key={`${note.x}-${note.y}-${note.text}`} {...note} />
          ))}
          {nodes.map((node) => (
            <CanvasNode key={node.id} node={node} />
          ))}
          {children}
        </div>
      </div>
    </div>
  );
}

function TicketWorkflow() {
  const nodes: NodeItem[] = [
    {
      id: "new",
      x: 90,
      y: 270,
      title: "New ticket",
      subtitle: "Webhook · Gmail · HubSpot",
      icon: Webhook,
      tone: "trigger",
    },
    {
      id: "postgres",
      x: 285,
      y: 270,
      title: "PostgreSQL",
      subtitle: "Persist ticket record",
      logo: "postgresql",
      tone: "data",
    },
    {
      id: "redis",
      x: 480,
      y: 270,
      title: "Queue job",
      subtitle: "Redis · enqueue processing",
      logo: "redis",
      tone: "data",
    },
    {
      id: "triage",
      x: 690,
      y: 270,
      title: "Triage Agent",
      subtitle: "Classifies intent, urgency and priority",
      icon: Bot,
      tone: "agent",
      tag: "LLM-powered",
      ports: [
        { label: "OpenAI LLM", logo: "openai", tone: "agent" },
        { label: "Ticket rules", icon: ListChecks, tone: "logic" },
        { label: "Ticket history", icon: FileText, tone: "data" },
      ],
    },
    {
      id: "knowledge",
      x: 1010,
      y: 270,
      title: "Knowledge Agent",
      subtitle: "Retrieves relevant document chunks",
      icon: Bot,
      tone: "agent",
      tag: "RAG retrieval",
      ports: [
        { label: "Embeddings", icon: Braces, tone: "agent" },
        { label: "Qdrant vector DB", logo: "qdrant", tone: "data" },
        { label: "Reranker", icon: ListChecks, tone: "logic" },
      ],
    },
    {
      id: "context",
      x: 1280,
      y: 270,
      title: "Build context",
      subtitle: "Ticket + triage + retrieved knowledge",
      icon: ClipboardList,
      tone: "logic",
      tag: "RAG context",
    },
    {
      id: "draft",
      x: 1510,
      y: 270,
      title: "Draft reply",
      subtitle: "Generate contextual response",
      icon: Sparkles,
      tone: "agent",
      tag: "Never auto-sends",
      ports: [{ label: "OpenAI LLM", logo: "openai", tone: "agent" }],
    },
    {
      id: "review",
      x: 1740,
      y: 270,
      title: "Operator reviews",
      subtitle: "Edit, approve or reject",
      icon: UserRoundCheck,
      tone: "human",
    },
    {
      id: "send",
      x: 1940,
      y: 270,
      title: "Operator sends",
      subtitle: "Original ticket channel",
      icon: Send,
      tone: "tool",
    },
  ];
  const edges: EdgeItem[] = [
    { from: "new", to: "postgres" },
    { from: "postgres", to: "redis" },
    { from: "redis", to: "triage" },
    { from: "triage", to: "knowledge" },
    { from: "knowledge", to: "context" },
    { from: "context", to: "draft" },
    { from: "draft", to: "review" },
    { from: "review", to: "send" },
  ];
  return (
    <CanvasShell
      width={2070}
      height={650}
      nodes={nodes}
      edges={edges}
      notes={[
        { x: 40, y: 28, width: 260, text: "Support Copilot · Ticket flow" },
        {
          x: 40,
          y: 82,
          width: 430,
          text: "RAG retrieves relevant knowledge and grounds the reply in evidence",
        },
        {
          x: 40,
          y: 570,
          width: 600,
          text: "Databases are independent services · dashed connectors represent agent sub-nodes",
        },
        {
          x: 1370,
          y: 570,
          width: 500,
          text: "Ticket events can trigger the Automation Rules workflow",
        },
      ]}
    >
      <div className="pointer-events-none absolute left-[895px] top-[220px] z-0 h-[345px] w-[230px] rounded-2xl border border-dashed border-slate-500/70 bg-slate-500/[0.025]" />
      <div className="pointer-events-none absolute left-[915px] top-[230px] z-0 rounded bg-[#17191d] px-2 py-1 text-[9px] font-semibold tracking-[.14em] text-slate-400">
        RAG · KNOWLEDGE RETRIEVAL
      </div>
    </CanvasShell>
  );
}

function ChatWorkflow() {
  const nodes: NodeItem[] = [
    {
      id: "ask",
      x: 90,
      y: 280,
      title: "Operator asks",
      subtitle: "Question or action in ticket chat",
      icon: MessageSquare,
      tone: "trigger",
    },
    {
      id: "ticket",
      x: 290,
      y: 280,
      title: "Ticket context",
      subtitle: "Facts, history and attached files",
      logo: "postgresql",
      tone: "data",
    },
    {
      id: "knowledge",
      x: 490,
      y: 280,
      title: "Search knowledge",
      subtitle: "Relevant company documentation",
      logo: "qdrant",
      tone: "data",
      tag: "RAG",
    },
    {
      id: "web",
      x: 690,
      y: 280,
      title: "Web search",
      subtitle: "Only when requested",
      icon: Globe,
      tone: "tool",
    },
    {
      id: "decision",
      x: 900,
      y: 280,
      title: "App action?",
      subtitle: "Does the request need a connected app?",
      icon: GitBranch,
      tone: "logic",
    },
    {
      id: "tools",
      x: 1190,
      y: 125,
      title: "Tools Agent",
      subtitle: "Selects and runs the requested app tool",
      icon: Bot,
      tone: "agent",
      ports: [
        { label: "OpenAI LLM", logo: "openai", tone: "agent" },
        { label: "Gmail", logo: "gmail" },
        { label: "Slack", logo: "slack" },
        { label: "HubSpot", logo: "hubspot" },
      ],
    },
    {
      id: "answer",
      x: 1190,
      y: 455,
      title: "LLM answer",
      subtitle: "Responds with retrieved sources",
      logo: "openai",
      tone: "agent",
      circle: true,
      tag: "OpenAI",
    },
    {
      id: "save",
      x: 1570,
      y: 280,
      title: "Save reply in chat",
      subtitle: "Persist message and action result",
      logo: "postgresql",
      tone: "data",
    },
  ];
  const edges: EdgeItem[] = [
    { from: "ask", to: "ticket" },
    { from: "ticket", to: "knowledge" },
    { from: "knowledge", to: "web" },
    { from: "web", to: "decision" },
    { from: "decision", to: "tools", curve: "up", label: "true" },
    { from: "decision", to: "answer", curve: "down", label: "false" },
    { from: "tools", to: "save", curve: "down" },
    { from: "answer", to: "save", curve: "up" },
  ];
  return (
    <CanvasShell
      width={1710}
      height={720}
      nodes={nodes}
      edges={edges}
      notes={[
        { x: 40, y: 28, width: 300, text: "Support Copilot · Ticket chat" },
        {
          x: 1000,
          y: 28,
          width: 540,
          text: "App writes require operator confirmation before execution",
          align: "center",
        },
        {
          x: 40,
          y: 625,
          width: 580,
          text: "Knowledge retrieval grounds the LLM answer in company documentation",
        },
      ]}
    />
  );
}

function AutomationWorkflow() {
  const nodes: NodeItem[] = [
    {
      id: "create",
      x: 100,
      y: 120,
      title: "Create rule",
      subtitle: "Choose event, app and action",
      icon: ClipboardList,
      tone: "trigger",
    },
    {
      id: "save-rule",
      x: 300,
      y: 120,
      title: "Save rule",
      subtitle: "Persist configuration",
      logo: "postgresql",
      tone: "data",
    },
    {
      id: "event",
      x: 100,
      y: 390,
      title: "Ticket event",
      subtitle: "Created · urgent · escalated",
      icon: Zap,
      tone: "trigger",
    },
    {
      id: "match",
      x: 300,
      y: 390,
      title: "Match rules",
      subtitle: "Find enabled matching rules",
      icon: ListChecks,
      tone: "logic",
    },
    {
      id: "check",
      x: 500,
      y: 390,
      title: "Check action",
      subtitle: "App connected and action allowed",
      icon: CheckCircle2,
      tone: "logic",
    },
    {
      id: "fill",
      x: 700,
      y: 390,
      title: "Fill from ticket",
      subtitle: "Subject · priority · message template",
      icon: FileText,
      tone: "logic",
    },
    {
      id: "approval",
      x: 900,
      y: 390,
      title: "Needs approval?",
      subtitle: "Default: yes · configurable per rule",
      icon: GitBranch,
      tone: "logic",
    },
    {
      id: "approve",
      x: 1150,
      y: 230,
      title: "Operator approves",
      subtitle: "Human confirmation",
      icon: UserRoundCheck,
      tone: "human",
    },
    {
      id: "automatic",
      x: 1150,
      y: 550,
      title: "Automatic",
      subtitle: "Only when explicitly configured",
      icon: Zap,
      tone: "logic",
    },
    {
      id: "compose",
      x: 1430,
      y: 390,
      title: "Compose action",
      subtitle: "Connect selected app",
      icon: Plug,
      tone: "tool",
    },
    {
      id: "slack",
      x: 1690,
      y: 230,
      title: "Slack",
      subtitle: "Post message",
      logo: "slack",
      tone: "tool",
    },
    {
      id: "gmail",
      x: 1690,
      y: 390,
      title: "Gmail",
      subtitle: "Send email",
      logo: "gmail",
      tone: "tool",
    },
    {
      id: "hubspot",
      x: 1690,
      y: 550,
      title: "HubSpot",
      subtitle: "Create note",
      logo: "hubspot",
      tone: "tool",
    },
    {
      id: "log",
      x: 1940,
      y: 390,
      title: "Execution log",
      subtitle: "Save success or failure",
      logo: "postgresql",
      tone: "data",
    },
  ];
  const edges: EdgeItem[] = [
    { from: "create", to: "save-rule" },
    { from: "event", to: "match" },
    { from: "match", to: "check" },
    { from: "check", to: "fill" },
    { from: "fill", to: "approval" },
    { from: "approval", to: "approve", curve: "up", label: "true" },
    {
      from: "approval",
      to: "automatic",
      curve: "down",
      label: "false · automatic",
    },
    { from: "approve", to: "compose", curve: "down" },
    { from: "automatic", to: "compose", curve: "up" },
    { from: "compose", to: "slack", curve: "up" },
    { from: "compose", to: "gmail" },
    { from: "compose", to: "hubspot", curve: "down" },
    { from: "slack", to: "log", curve: "down" },
    { from: "gmail", to: "log" },
    { from: "hubspot", to: "log", curve: "up" },
  ];
  return (
    <CanvasShell
      width={2180}
      height={760}
      nodes={nodes}
      edges={edges}
      notes={[
        {
          x: 40,
          y: 28,
          width: 680,
          text: "SETUP ONCE · Create and save the rule configuration",
        },
        {
          x: 40,
          y: 295,
          width: 680,
          text: "RUNTIME · Runs on every matching ticket event",
        },
        {
          x: 1460,
          y: 680,
          width: 520,
          text: "Execution result saved · succeeded / failed",
        },
      ]}
    />
  );
}

const workflowTabs: { key: WorkflowKey; label: string }[] = [
  { key: "ticket", label: "New Ticket" },
  { key: "chat", label: "Ticket Chat" },
  { key: "automation", label: "Automation Rules" },
];

export function AgentStudio() {
  const [active, setActive] = useState<WorkflowKey>("ticket");
  const content = {
    ticket: {
      title: "New Ticket Workflow",
      description:
        "Ticket intake, triage, knowledge retrieval and an operator-approved response.",
    },
    chat: {
      title: "Ticket Chat Workflow",
      description:
        "Answer operator questions with evidence, or invoke connected apps when an action is requested.",
    },
    automation: {
      title: "Automation Rules Workflow",
      description:
        "Configure a rule once and run its selected action on matching ticket events.",
    },
  }[active];

  return (
    <div className="space-y-5">
      <header>
        <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-violet-500/20 bg-violet-500/[0.07] px-3 py-1 text-[10px] font-semibold tracking-[.14em] text-violet-300">
          <span className="size-1.5 animate-pulse rounded-full bg-violet-400" />{" "}
          DEMO ENVIRONMENT
        </div>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
          Agent Studio
        </h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
          Explore how Support Copilot coordinates agents, data stores and
          connected tools.
        </p>
      </header>
      <div className="flex flex-wrap gap-1 rounded-xl border bg-card p-1.5">
        {workflowTabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActive(tab.key)}
            aria-pressed={active === tab.key}
            className={`rounded-lg px-4 py-2.5 text-xs font-medium transition-colors ${active === tab.key ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:bg-muted hover:text-foreground"}`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <section className="overflow-hidden rounded-2xl border border-white/10 bg-[#17191c] shadow-xl">
        <div className="border-b border-white/10 bg-[#202226] px-4 py-4 sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                {content.title}
              </h2>
              <p className="mt-1 text-[11px] leading-5 text-slate-400">
                {content.description}
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/20 bg-emerald-400/[0.06] px-2.5 py-1 text-[9px] text-emerald-300">
              <span className="size-1.5 animate-pulse rounded-full bg-emerald-400" />{" "}
              Workflow preview
            </span>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-2 text-[10px] text-slate-500">
            <span className="inline-flex items-center gap-2">
              <span className="w-7 border-t border-slate-300" /> Solid line =
              execution order
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="w-7 border-t border-dashed border-slate-400" />{" "}
              Dashed line = agent sub-node
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="size-2 rounded-full bg-sky-400" /> Animated
              execution signal
            </span>
          </div>
        </div>
        {active === "ticket" && <TicketWorkflow />}
        {active === "chat" && <ChatWorkflow />}
        {active === "automation" && <AutomationWorkflow />}
      </section>
      <p className="text-[11px] leading-5 text-muted-foreground">
        Illustrative workflow. Customer-facing replies and connected-app write
        actions remain subject to operator approval.
      </p>
    </div>
  );
}
