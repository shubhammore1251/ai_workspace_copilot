# Support Copilot — Frontend

The frontend is the operator-facing workspace for Support Copilot. It presents ticket operations, ticket conversations, company knowledge, connected integrations, automations, insights, settings, and administration.

For the product overview and cross-service architecture, see the [root README](../README.md) and [system architecture](../docs/SYSTEM_ARCHITECTURE.md). For the Python API and background services, see the [backend README](../python_backend/README.md).

## Technology

- Next.js 16 App Router
- React 19 and TypeScript
- Tailwind CSS 4
- shadcn/ui and Radix UI primitives
- Axios for API transport
- React Hook Form and Zod for form state and validation
- Zustand for shared client state where needed
- Recharts for data visualization
- Lucide React and Iconify for icons

The exact dependency versions are defined in `package.json` and `package-lock.json`.

## Application structure

```text
src/
├── app/
│   ├── (auth)/                 # Sign-in, sign-up, verification, recovery
│   ├── (onboarding)/           # Knowledge setup
│   ├── (workspace)/            # Main support workspace
│   ├── (admin)/                # Platform administration
│   ├── layout.tsx              # Root layout and providers
│   ├── page.tsx                # Public landing page
│   ├── robots.ts
│   └── sitemap.ts
├── components/
│   ├── landing/                # Public product website
│   ├── layouts/                # Workspace and auth shells
│   ├── tickets/                # Ticket assistant and action review UI
│   ├── knowledge/
│   ├── automations/
│   ├── connections/
│   ├── insights/
│   ├── shared/
│   └── ui/                     # Shared UI primitives
├── hooks/
├── lib/
│   └── api/
│       ├── services/           # Feature-oriented API modules
│       ├── client.ts
│       ├── request.ts
│       ├── csrf.ts
│       ├── errors.ts
│       └── demo-adapter.ts
└── store/
```

## Main workspace areas

| Area | Responsibility |
|---|---|
| Dashboard | Workspace overview and support activity |
| Inbox | Ticket listing, filters, and ticket detail |
| Ticket assistant | Ticket-scoped conversations, evidence, attachments, drafts, connected actions, and approval status |
| Knowledge | Workspace knowledge sources and ingestion status |
| Chat | Workspace conversations and file-based knowledge assistance |
| Connections | Connected providers and support inbox configuration |
| Automations | Automation rules and execution history |
| Insights / Analytics | Support metrics and insight views |
| Settings | Workspace configuration and usage limits |
| Admin | Platform administration, security, MFA, and LLM usage views |
| Agent Studio | Illustrative workflow diagrams; not a live backend execution viewer |

## API integration

Feature-oriented API modules live under `src/lib/api/services/`, including authentication, tickets, chat, files, connectors, integrations, pending actions, automations, insights, dashboard, and administration.

Components should use these service modules rather than building ad hoc HTTP calls. The shared request layer unwraps API envelopes, normalizes errors, and provides common GET/POST/PATCH/PUT/DELETE helpers.

The frontend is a client of the backend, not an authority for application data or permissions. Resource ownership, role checks, workflow transitions, and external action validation must be enforced by the backend.

## Authentication and request security

The application uses the backend's database-backed session model with HttpOnly cookies. The frontend API client sends credentials as required by the backend and bootstraps a CSRF token for state-changing requests.

When adding API behavior:

- Preserve the shared credential and CSRF behavior.
- Handle `401` and authorization failures explicitly; do not silently convert them into empty data.
- Do not store session secrets or provider credentials in browser storage.
- Do not trust client-provided resource IDs as proof of ownership.
- Keep draft generation, pending approval, and completed external execution visually distinct.

## Requirements

- Node.js compatible with the installed Next.js version.
- npm.
- A reachable backend for authenticated features.

## Environment

Create `.env.local` in this directory:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
NEXT_PUBLIC_SITE_URL=http://localhost:3000
```

For production, set `NEXT_PUBLIC_API_BASE_URL` to the deployed API root including `/api/v1`, and set `NEXT_PUBLIC_SITE_URL` to the public frontend origin. The site URL is used for canonical metadata, Open Graph URLs, sitemap output, and the robots sitemap reference.

`NEXT_PUBLIC_*` values are exposed to the browser. Never put API keys, OAuth secrets, database credentials, or other private configuration in them.

## Local development

```bash
npm install
npm run dev
```

Open <http://localhost:3000>.

## Quality checks

```bash
npm run lint
npm run build
```

Run both checks before a release. A production build requires the application's normal environment configuration and a reachable/configured backend is needed for end-to-end validation.

## Demo mode

Set `NEXT_PUBLIC_DEMO_MODE=true` at build time to use the in-memory demo adapter.

- The same pages, service modules, request parameters, response envelopes, and UI components remain in use.
- Demo fixtures cover dashboard, tickets, ticket conversations and tool actions, knowledge files, connector accounts, credentials, pending approvals, automations, insights, and workspace chat.
- Mutations update in-memory demo state for the current browser session.
- Demo mode does not call FastAPI, Gmail, Slack, HubSpot, or Composio.
- The workspace header displays a persistent Demo Mode banner.

Unset the variable or set it to `false` to use the normal backend-connected transport.

## Production considerations

- Serve the frontend over HTTPS.
- Configure the backend's allowed frontend origins to the exact deployed origin(s).
- Validate cookie `Secure`, `SameSite`, and domain behavior against the actual frontend/API hosting topology.
- Keep secrets out of client-side environment variables and browser logs.
- Validate loading, empty, error, and success states for API-backed screens.
- Confirm that customer-facing actions accurately distinguish generated drafts, approval requests, and completed provider operations.

## Related documentation

- [Project overview](../README.md)
- [System architecture](../docs/SYSTEM_ARCHITECTURE.md)
- [AI engineering design](../docs/AI_ENGINEERING_DESIGN.md)
- [Backend README](../python_backend/README.md)