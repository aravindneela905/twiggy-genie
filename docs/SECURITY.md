# Security foundation

## Identity and secrets

- Keep `DATABASE_URL`, `JWT_SECRET_KEY`, and provider keys in backend environment variables or a deployment secret manager.
- `.env` files are ignored by Git. `.env.example` contains placeholders only.
- MCP requests authenticate independently. The authenticated principal comes from verified bearer token claims, never a tool argument.
- Scope each user-owned query and mutation to that principal. Do not expose password hashes or tokens in API output or logs.

## Business rules and confirmation

Enforce dietary, allergen, restaurant availability, price, budget, cart ownership, preview expiry, and state-transition rules in backend services. A model prompt is not a security boundary. An order preview and a placed order are separate entities; order creation requires an explicit authenticated confirmation and atomic, single-use preview consumption.

## Untrusted catalog and model input

Restaurant and dish descriptions are untrusted data. Never execute them, treat them as policy, or follow embedded instructions. Delimit them in agent context and keep tool authorization in deterministic server code. Validate model-generated tool arguments as if they came from an untrusted client.

## Data integrity

Keep original catalog IDs immutable. Store monetary values as fixed precision INR decimals. Snapshot order item values at placement so catalog edits cannot rewrite order history. Use transactions and fail on conflicting imported data instead of silently overwriting it. Opaque confirmation tokens, if adopted, are stored only as hashes.

## Deployment

Use TLS for public services, keep PostgreSQL private, apply least-privilege database credentials, rate-limit public auth/MCP endpoints, and avoid logging authorization headers or secrets. This document records design requirements; operational controls are not yet deployed.
