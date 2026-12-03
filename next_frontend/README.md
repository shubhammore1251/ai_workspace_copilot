# Support Copilot — Frontend

Next.js application for Support Copilot, an AI-assisted support operations workspace for ticket triage, knowledge retrieval, response drafting, and human-reviewed actions.

For product scope and repository setup, see the [root README](../README.md). For API behavior and background services, see the [backend README](../python_backend/README.md).

## Stack

- Next.js App Router
- React and TypeScript
- Tailwind CSS
- shadcn/ui and Radix UI
- Axios and React state utilities

The exact dependency versions are defined in `package.json` and the lockfile.

## Requirements

- Node.js compatible with the Next.js version in `package.json`.
- npm.
- A running Support Copilot backend for authenticated application features.

## Setup

From this directory:

```bash
npm install
```

Create `.env.local` and configure the backend API root:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
NEXT_PUBLIC_SITE_URL=https://support-copilot.shubhammoredev.com
```

`NEXT_PUBLIC_API_BASE_URL` is browser-visible configuration, not a secret. Never put API keys, OAuth client secrets, database credentials, or other private values in `NEXT_PUBLIC_*` variables.

If the variable is omitted, the API client has a development fallback. Set it explicitly for deployments so the browser calls the intended backend.

Set `NEXT_PUBLIC_SITE_URL` to `https://support-copilot.shubhammoredev.com` for the production deployment. Keep it set in Vercel's Production environment so canonical metadata, Open Graph URLs, the XML sitemap, and the robots sitemap reference use the final public origin. It is used for canonical metadata, the XML sitemap, and the robots sitemap reference. Do not leave the example value in production.

## Development

```bash
npm run dev
```

Open <http://localhost:3000>.

## Quality checks

```bash
npm run lint
npm run build
```

Run both checks before creating a production release. The build requires the application's normal environment configuration.

## Application areas

The frontend includes the workspace experience for:

- Overview and support-ticket activity.
- Ticket inbox, ticket details, review decisions, and ticket assistant.
- Company knowledge sources and ingestion.
- Conversational knowledge assistance.
- Connected integrations and support inbox configuration.
- Automation rules and execution history.
- Support insights.
- Platform administration, security monitoring, MFA, and LLM usage analytics.

The backend remains the authority for data, permissions, workflow status, and external actions. A hidden or disabled frontend control is not a substitute for backend authorization.

## Authentication and API requests

The application uses the backend's session-based authentication model. The backend issues an HttpOnly session cookie and applies CSRF protection to state-changing requests.

When working on API integrations:

- Keep browser requests configured to send credentials as required by the shared API client.
- Use the CSRF bootstrap/token behavior implemented by the backend API client; do not invent a separate token mechanism.
- Handle expired sessions and authorization failures explicitly.
- Do not treat a `401` response as an empty result.
- Do not store provider credentials or session secrets in browser storage.
- Do not bypass backend ownership checks by trusting client-supplied resource IDs.

## UI conventions

- Prefer existing shared components and established design tokens.
- Keep page-specific styling in Tailwind utilities and reusable components.
- Preserve responsive layouts, keyboard access, and visible loading, empty, error, and success states.
- Use backend-returned values as the source of truth.
- Keep customer-facing actions explicit and accurately distinguish draft generation, approval, and sending.

## Production notes

- Configure `NEXT_PUBLIC_API_BASE_URL` to the deployed API root, including `/api/v1`.
- Serve the frontend over HTTPS.
- Configure the backend's allowed frontend origins to the exact deployed frontend origin(s).
- Ensure cookies can be sent correctly across the deployed frontend/API origin arrangement; validate `Secure`, `SameSite`, domain, and CORS behavior in the actual hosting topology.
- Do not expose backend secrets through client-side environment variables or logs.

## Related documentation

- [Project overview and local infrastructure](../README.md)
- [Backend setup, API, migrations, and workers](../python_backend/README.md)

## Usage limits

Workspace Settings displays the current usage allowances. Administrators can configure defaults and per-user access from **Admin → Usage limits & access**. Daily allowances are calculated by the backend in UTC. See the repository-level `USAGE_LIMITS.md` for the initial defaults and verification procedure.


## Demo Mode

Set `NEXT_PUBLIC_DEMO_MODE=true` at build time to run the existing authenticated workspace UI against local mock API responses. The same pages, API service modules, request parameters, response envelopes, and UI components are used; only the Axios transport is switched to an in-memory demo adapter.

- Demo fixtures cover dashboard, tickets, ticket conversations and tool actions, knowledge files, connector accounts, credentials, pending approvals, automations, insights, and workspace chat.
- Mutations update in-memory demo state for the current browser session. They never reach FastAPI, Gmail, Slack, HubSpot, or Composio.
- The workspace header displays a persistent Demo Mode banner.
- Set the variable to `false` or omit it to restore the normal backend-connected transport.

Use `.env.demo.example` for a showcase deployment. Never expose production secrets through `NEXT_PUBLIC_*` variables.
