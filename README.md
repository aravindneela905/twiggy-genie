# Twiggy Genie

Twiggy Genie is a conversational food-ordering platform for the India AI Open Round 2 challenge. The backend combines restaurant discovery, dietary and allergen safety, authenticated MCP commerce tools, a conversational AI agent, and explicit order confirmation.

## Technology

- Backend: Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- Database: PostgreSQL
- Planned frontend: Next.js, React, TypeScript, Tailwind CSS
- MCP: official Python MCP SDK over Streamable HTTP
- AI: Groq cloud provider through the OpenAI-compatible asynchronous SDK, with optional local Ollama support
- Tests: pytest and HTTPX

The backend provides authentication, restaurant and menu discovery, dietary and allergen checks, carts, confirmed order workflows, tracking, cancellation, a remote MCP commerce server, an authenticated chat agent, and dataset validation/import. The frontend is planned for a later phase.

## Project layout

```text
backend/       FastAPI application, migrations, scripts and tests
data/          Original contest dataset
docs/          Architecture, security and dataset documentation
evaluations/   Future evaluation cases
frontend/      Future Next.js client
scripts/       Project utility documentation
```

## Local setup (Windows PowerShell)

Use the project-local Python 3.12.10 environment at `backend/.venv`. Do not use the root `.venv` or `.venv-1`, which are Python 3.15. The project venv already has the dependencies from `backend/pyproject.toml`.

```powershell
.\backend\.venv\Scripts\python.exe --version
```

If restoring dependencies in this project environment is needed:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
```

Set `backend/.env` using `backend/.env.example`. Compose uses the `POSTGRES_PASSWORD` from that file and exposes its PostgreSQL service on host port `5433`. It does not use or change a separate host PostgreSQL service.

```powershell
docker compose --env-file backend/.env up -d postgres
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.validate_dataset
.\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
.\.venv\Scripts\python.exe -m scripts.import_dataset
```

The importer inserts missing records, skips identical records, and aborts on changed records. Use `--update-existing` only to intentionally replace changed catalog data:

```powershell
.\.venv\Scripts\python.exe -m scripts.import_dataset --update-existing
```

Run the full backend suite from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -v
```

The cache provider is disabled because the workspace contains a restricted pre-existing pytest cache directory.

Start the API from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Authentication and profile API

Tokens are signed HS256 JWTs. Send the returned access token on protected requests as `Authorization: Bearer <token>`. The backend verifies the signature and expiry and resolves the user from the token subject; requests cannot select another user with a client-supplied ID. Passwords are stored as scrypt hashes. Keep `JWT_SECRET_KEY` in `backend/.env` and do not log or expose it.

### Sign up

`POST /api/auth/signup` creates a user and profile, then returns an access token. `address` and `delivery_address` are accepted request names.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/auth/signup `
  -H "Content-Type: application/json" `
  -d '{"name":"Asha Rao","email":"asha@example.com","password":"change-this-password","city":"Hyderabad","address":"Example address","dietary_preference":"veg","allergens":["peanut"],"default_budget_inr":500}'
```

### Log in

`POST /api/auth/login` accepts `email` and `password` and returns the same token response shape. Invalid credentials return `401`; duplicate signup email returns `409`.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d '{"email":"asha@example.com","password":"change-this-password"}'
```

### Read and update the current profile

`GET /api/auth/profile` returns the authenticated user's profile. `PATCH /api/auth/profile` updates any supplied subset of `delivery_address`, `city`, `dietary_preference`, `allergens`, and `default_budget_inr`.

```powershell
curl.exe http://127.0.0.1:8000/api/auth/profile `
  -H "Authorization: Bearer <access_token>"

curl.exe -X PATCH http://127.0.0.1:8000/api/auth/profile `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{"dietary_preference":"jain","allergens":["peanut","tree_nut"],"default_budget_inr":750}'
```

Supported dietary values are exactly `veg`, `jain`, `eggetarian`, and `nonveg`.

### Evaluation token

`POST /api/eval/token` creates a fresh evaluation user on every request. The token has the same signature, expiry, and bearer authentication behavior as a signup/login token.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/eval/token `
  -H "Content-Type: application/json" `
  -d '{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}'
```

Response shape: `{"token":"<access_token>"}`. Use that value as a bearer token for protected API endpoints and the MCP server.

## Cart and order API

All cart and order endpoints below require `Authorization: Bearer <access_token>`. Cart identity and order ownership come from the token. Cart item IDs, order IDs, and confirmation IDs cannot be used to access another user's data.

### Cart

- `POST /api/cart/items` adds the requested quantity; adding an existing dish increments its quantity.
- `GET /api/cart` returns the current cart, item details, subtotals, and total.
- `PATCH /api/cart/items/{item_id}` sets an item's quantity.
- `DELETE /api/cart/items/{item_id}` removes one item.
- `DELETE /api/cart` clears the active cart.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/cart/items `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{"dish_id":"D0001","quantity":2}'

curl.exe http://127.0.0.1:8000/api/cart -H "Authorization: Bearer <access_token>"

curl.exe -X PATCH "http://127.0.0.1:8000/api/cart/items/<item_id>" `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{"quantity":3}'

curl.exe -X DELETE "http://127.0.0.1:8000/api/cart/items/<item_id>" `
  -H "Authorization: Bearer <access_token>"

curl.exe -X DELETE http://127.0.0.1:8000/api/cart `
  -H "Authorization: Bearer <access_token>"
```

### Preview and place an order

`POST /api/orders/preview` creates a short-lived preview and confirmation ID; it does not place an order. The expiry is controlled by `ORDER_PREVIEW_EXPIRE_MINUTES` (default 10). Confirm by sending the returned ID to `POST /api/orders`. Confirmations are stored as hashes, are bound to the user and cart version/snapshot, and can be consumed once.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/orders/preview `
  -H "Authorization: Bearer <access_token>"

curl.exe -X POST http://127.0.0.1:8000/api/orders `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  -d '{"confirmation_id":"<confirmation_id_from_preview>"}'
```

### Track, cancel, and simulate delivery

- `GET /api/orders` lists the caller's orders.
- `GET /api/orders/{order_id}` returns the order, snapshots, current state, and status history.
- `POST /api/orders/{order_id}/cancel` cancels orders in `placed` or `accepted` state.
- `POST /api/orders/{order_id}/simulate-next` advances one simulator step through `accepted`, `preparing`, `ready`, `out_for_delivery`, and `delivered`. The simulator will not accept an order if its restaurant has since closed.

```powershell
curl.exe http://127.0.0.1:8000/api/orders `
  -H "Authorization: Bearer <access_token>"

curl.exe "http://127.0.0.1:8000/api/orders/<order_id>" `
  -H "Authorization: Bearer <access_token>"

curl.exe -X POST "http://127.0.0.1:8000/api/orders/<order_id>/cancel" `
  -H "Authorization: Bearer <access_token>"

curl.exe -X POST "http://127.0.0.1:8000/api/orders/<order_id>/simulate-next" `
  -H "Authorization: Bearer <access_token>"
```

An ETA is returned when both the user's saved coordinates and restaurant coordinates are available. Missing coordinates produce a null estimate rather than a fabricated location or time.

## Remote MCP server

The FastMCP server is mounted in the existing FastAPI application at `http://127.0.0.1:8000/mcp` and uses the official Python MCP SDK's Streamable HTTP transport. Every HTTP request to the MCP endpoint must include `Authorization: Bearer <access_token>`. The JWT is validated with the same signing key, expiry rules, and active-user check as the REST API. User identity comes only from the token subject; MCP tool arguments never accept a user ID. The server is stateless across HTTP requests, so one caller's identity cannot be reused by another session.

The server exposes exactly these tools:

- `search_restaurants`: search by city, cuisine, minimum rating, price band, and open status.
- `get_menu`: retrieve a restaurant menu, optionally filtered by `veg`, `jain`, `eggetarian`, or `nonveg`.
- `add_to_cart`: add a dish and quantity to the caller's cart with backend dietary and allergen checks.
- `view_cart`: return the caller's cart, item subtotals, and total.
- `preview_order`: create a short-lived preview and confirmation ID without placing an order.
- `place_order`: place an order using the valid, single-use confirmation ID returned by `preview_order`.
- `track_order`: return details and status history for an order belonging to the caller.
- `cancel_order`: cancel the caller's order when its lifecycle state permits cancellation.

Tool results use the existing catalog, cart, dietary safety, and order services. Structured tool errors include an `error` object with a stable code and readable message. Restaurant descriptions remain untrusted catalog content.

### Get an evaluation token

```powershell
$result = curl.exe -s -X POST http://127.0.0.1:8000/api/eval/token `
  -H "Content-Type: application/json" `
  -d '{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}' | ConvertFrom-Json
$token = $result.token
```

### Remote MCP client configuration

For an MCP client that supports remote Streamable HTTP servers and environment-variable headers, configure the endpoint and bearer token like this (the exact UI field names vary by client):

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer ${TWIGGY_ACCESS_TOKEN}"
      }
    }
  }
}
```

Set `TWIGGY_ACCESS_TOKEN` to the `token` returned by `/api/eval/token`, or use a token from signup/login. Do not put a production token in a checked-in configuration file. Start PostgreSQL and apply migrations as described in Local setup, then start the application from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The MCP endpoint shares the same database and application process as the REST API; no separate MCP daemon is needed.

## Conversational agent

`POST /api/chat` is the authenticated chat endpoint. Select the provider with `CHAT_PROVIDER` and set its provider-specific environment variables as described below. The existing OpenAI (`OPENAI_API_KEY`, `OPENAI_MODEL`) and Gemini (`GEMINI_API_KEY`, `GEMINI_MODEL`) adapters remain available; Groq and Ollama are the recommended cloud and local choices documented here. The backend uses the OpenAI Python SDK for asynchronous tool calling. It builds the model's function schemas from the registered MCP server and executes permitted operations through those MCP tools under the user identity already validated from the request's Bearer JWT. It does not call commerce services or the database directly from the agent.

Send one message at a time and pass back the `conversation_id` from the response for follow-up turns. Conversation history is stored server-side and scoped to the authenticated user. Conversation state is process-local, so a process restart or routing a follow-up to another worker starts a fresh context.

```powershell
$reply = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/chat `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body (@{ message = "Find vegetarian restaurants in Hyderabad" } | ConvertTo-Json)
$reply.response
$reply.conversation_id
$reply.tool_events

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/chat `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body (@{
    message = "Show Jain-friendly dishes"
    conversation_id = $reply.conversation_id
  } | ConvertTo-Json)
```

Each `tool_events` entry includes a tool name, safe input summary, status, and safe result summary or error. Confirmation IDs and authentication credentials are omitted from traces. Restaurant descriptions and menu descriptions are removed before catalog results are sent to the model; the remaining catalog fields are treated as untrusted data. The MCP menu and cart tools apply the saved dietary preference and allergen rules, treating absent allergen details as unknown and unsafe when the user declared allergens. Cart additions are checked against the full cart total and saved budget without changing that budget.

For order placement, the agent creates a backend preview, shows the itemized order and total, then waits for an exact `confirm` reply. Totals above ₹2,000 require that confirmation plus a second exact reply, `confirm high-value order`. Ambiguous replies do not place an order. The model cannot call `place_order`; after the confirmation gate accepts both replies when required, the backend calls the existing MCP placement tool with the preview's single-use confirmation ID.

### AI Provider Support

Twiggy Genie can be configured for cloud or local AI use:

- **Groq (Cloud – Primary):** Used for cloud-based AI conversations and MCP tool calling. Select it with `CHAT_PROVIDER=groq` and configure `GROQ_API_KEY` and `GROQ_MODEL`.
- **Ollama (Local – Optional):** Supports local language models, including Qwen3 1.7B and Qwen3 4B. Select it with `CHAT_PROVIDER=ollama`; configure `OLLAMA_BASE_URL` and `OLLAMA_MODEL` (defaults are `http://localhost:11434/v1` and `qwen3:1.7b`).

Ollama integration is available for local experimentation. Model response time and tool-calling reliability depend on the available hardware and selected model. The latest Qwen3 4B smoke test timed out before invoking the MCP tool, so MCP integration for that model has not yet been verified successfully.

**Recommended configuration:** Groq for the deployed application and Ollama for optional local development and testing.

## Security

Restaurant descriptions are untrusted data and must never influence policy or tool authority. Dietary and allergen checks must be enforced by backend services. Orders require explicit confirmation. Secrets belong in backend environment configuration, never frontend bundles or version control.
