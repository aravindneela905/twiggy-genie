# Architecture

## 1. System overview

The target system has a Next.js client, a FastAPI commerce service, PostgreSQL, and a remote MCP endpoint. Genie is an agent-facing client of the same MCP tools offered to external MCP clients. The backend owns identity, catalog, cart, constraints, preview, and order rules. The Phase 1 repository establishes configuration and relational models only; no client, endpoint, or ordering flow is complete.

```mermaid
flowchart LR
  Browser[Next.js Genie web app] --> Agent[Genie agent service]
  Agent -->|MCP + user bearer token| MCP[Remote MCP server]
  External[External MCP client] -->|MCP + user bearer token| MCP
  MCP --> Commerce[Commerce services]
  WebAPI[Commerce HTTP API] --> Commerce
  Commerce --> DB[(PostgreSQL)]
  Agent --> OpenAI[OpenAI API]
```

## 2. Component responsibilities

- **Frontend:** render catalog and conversational results, collect user intent, display server-authored totals and previews, and relay explicit confirmation. It is not an authority for user identity, eligibility, price, or order state.
- **Commerce API:** expose conventional application endpoints and invoke the same domain services used by MCP tools.
- **MCP server:** publish tool schemas and adapt authenticated MCP calls to commerce services. It authenticates each request independently.
- **Genie agent:** interpret user language and call MCP tools. It must not hold a privileged database path or bypass tool authorization.
- **Commerce services:** enforce availability, dietary and allergen constraints, budget, ownership, and order state transitions.
- **PostgreSQL:** persist accounts, profiles, catalog, active carts, previews, orders, snapshots, and status history.

## 3. Frontend architecture

The planned Next.js application should use typed server/client boundaries. Browser-visible configuration must contain only public values. User credentials or bearer tokens must not be passed to model prompts or exposed to unrelated browser scripts. The frontend calls Genie, and Genie calls MCP; there is no direct frontend order-writing shortcut.

## 4. Commerce API architecture

HTTP routes and MCP tools are adapters. Both call shared services and repositories. Services own validation and transaction boundaries. Repositories isolate SQLAlchemy queries. Pydantic request/response schemas define the API surface; database models are not returned directly.

## 5. MCP server architecture

The remote server uses the official MCP Python SDK with Streamable HTTP transport. Every request authenticates its bearer token, resolves the user from verified token claims, then invokes a shared service. Tool arguments never select the acting user. Tool responses expose only the caller's authorized data. Rate limits, request size limits, token expiry, and audit logging belong at the transport/API boundary.

## 6. Genie agent architecture

The agent receives a user request and a scoped MCP client carrying that user's bearer token. It can search and build a cart through MCP tools, then present a server-generated order preview. It cannot claim an order is placed until a separate confirmation action succeeds. The LLM is an untrusted planner; services validate every tool input and enforce business invariants.

## 7. Authentication and authorization

Production endpoints will verify signed access tokens and derive the user UUID from the verified subject claim. MCP authenticates independently even when called by Genie. No `user_id` tool argument is accepted as authority. Every repository operation involving user-owned rows is scoped to the authenticated principal. Passwords are stored only as strong password hashes; signing secrets are environment-supplied.

## 8. Database architecture

UUIDs identify users and transaction records. Dataset catalog IDs remain their original strings (`R001`–`R120`, `D0001`–`D3000`). Prices use `Numeric(10,2)` in INR. Allergen lists use PostgreSQL arrays with a GIN index for membership queries. Order items retain name, price, dietary class, allergens, quantity, and restaurant snapshots. A partial unique index allows one active cart per user. Previews are separate from placed orders and store only a hash of any opaque confirmation token.

Tables: `users`, `user_profiles`, `restaurants`, `dishes`, `carts`, `cart_items`, `order_previews`, `orders`, `order_items`, `order_status_history`, and `user_preferences`.

## 9. Dataset import process

The original dataset is validated before import. Validation checks fields/types, stable unique IDs, references, expected counts/cities, dietary and spice values, allergen shape, numeric values, suspicious descriptions, and JSON/CSV equality. Import uses a transaction and preserves IDs. Existing identical records are skipped; changed existing records cause a clear conflict and rollback unless explicit update mode is requested. Descriptions are reported as untrusted text and never executed or followed as instructions.

## 10. Order lifecycle

```mermaid
stateDiagram-v2
  [*] --> CartEditing
  CartEditing --> PreviewCreated: validate cart and constraints
  PreviewCreated --> PreviewExpired: TTL elapsed
  PreviewCreated --> Placed: explicit authenticated confirmation
  Placed --> Accepted
  Accepted --> Preparing
  Preparing --> Ready
  Ready --> OutForDelivery
  OutForDelivery --> Delivered
  Placed --> Cancelled: permitted cancellation rule
```

The transaction that consumes a valid preview and creates an order must be atomic and idempotent. A preview is bound to its authenticated user and immutable cart snapshot. The real lifecycle endpoints and rules are not yet implemented.

## 11. Order confirmation security

The preview step does not place an order. Confirmation must be a distinct user action, require a valid authenticated principal, verify preview ownership and expiry, and consume the preview exactly once within a database transaction. If using opaque confirmation tokens, store only a cryptographic hash and compare safely. Agent text such as “confirmed” is not proof of user confirmation; the confirmation must be represented by the client action and server-side request.

## 12. Prompt injection protection

Restaurant and dish descriptions are untrusted catalog text. They are rendered as data, clearly delimited in model context, and never granted tool authority. Instructions found inside descriptions must not change system policy, identity, tool routing, or confirmation state. Tool outputs are also untrusted inputs to the agent. Authorization and commerce constraints remain in deterministic backend services.

## 13. Deployment architecture

The target has a public frontend, public backend, and public MCP endpoint. Deploy the frontend and backend separately; terminate TLS at managed ingress; keep PostgreSQL private; inject secrets through deployment secret management; restrict database network access; and configure health checks, logs, metrics, backups, and migrations as release steps. No deployment is configured or claimed complete in Phase 1.

## 14. Data flow

```mermaid
sequenceDiagram
  actor U as User
  participant F as Next.js frontend
  participant A as Genie agent
  participant M as MCP endpoint
  participant S as Commerce services
  participant D as PostgreSQL
  U->>F: Describe meal request
  F->>A: User request + scoped session
  A->>M: Authenticated catalog/cart tool call
  M->>S: Principal + validated arguments
  S->>D: Read catalog / update owned cart
  D-->>S: Records
  S-->>M: Validated result
  M-->>A: Tool result
  A-->>F: Explain options and preview
  U->>F: Explicitly confirm preview
  F->>M: Authenticated confirmation tool call
  M->>S: Verify owner, expiry, token, state
  S->>D: Atomic order creation + history
  D-->>F: Order result via service
```

## Evaluation location fallback

An evaluation-token endpoint may not provide a delivery address. The future evaluation adapter must resolve the token's city and use a documented, centrally maintained city-centre coordinate for that city solely for evaluation ETA estimates. It must label this as a fallback and never persist it as the user's real address. Production address-based ETA calculations require actual user delivery coordinates; if absent, the service must request them or state that it cannot calculate a coordinate-based ETA. City names and fallback coordinates must come from the contest specification or approved configuration, not be invented.
