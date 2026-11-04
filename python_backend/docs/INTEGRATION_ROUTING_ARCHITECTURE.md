# Integration Routing Architecture

## Provider registration
`app/tools/registry.py` is the single provider catalogue. Each entry contains
its provider slug, display name, natural-language aliases, category, logo
metadata, and Composio auth-config setting. The connector API and Pydantic
provider type derive from this catalogue.

## Runtime resolution
The supervisor uses the same aliases to route explicit connected-provider
operations to the Tools Agent. The runtime integration registry returns
supported providers, user-scoped connection state, safe connection display
metadata, and the common access policy. The LLM sees this registry for
ambiguous/generic requests; explicit provider operations do not depend on an
LLM routing guess.

## Dynamic discovery and execution
The Tools Agent resolves a named provider from registration metadata. Generic
email requests use the provider category and connected-provider state. After
intent resolution, Composio tool schemas are discovered dynamically only for
the selected provider(s). Tool names are classified by provider prefix and
operation semantics; unknown and destructive/access-control tools fail closed.

## Mutation approval
Reads execute immediately through the account-scoped executor. Non-destructive
mutations are persisted as pending actions and are not invoked by discovery or
the Tools Agent. The approval service is the only path that executes a pending
mutation. A pending action is marked completed only after the provider reports
success. Destructive and permission-changing operations remain blocked.

## Adding a provider
Add one entry to `PROVIDER_REGISTRY` with:
- stable Composio provider slug;
- display name and natural-language aliases;
- provider category;
- logo metadata and auth-config setting.

The connector API catalogue, provider validation schema, supervisor alias
resolution, and Tools Agent provider selection derive from that registration.
Composio action schemas remain dynamically discovered; no per-action schema
or provider branch is required in supervisor routing.
