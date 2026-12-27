# Twiggy Genie Frontend

Next.js App Router interface for the authenticated Twiggy Genie backend. The UI uses real REST endpoints for authentication, profiles, restaurant search, menus, cart operations, chat, and order tracking. It does not create mock restaurants, carts, or orders.

## Requirements and setup

Use Node.js 20.9 or newer and npm. In PowerShell, from `frontend/`:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_BACKEND_URL` in `.env.local` to the FastAPI base URL. The default value targets `http://127.0.0.1:8000`. The backend's `CORS_ORIGINS` must include the frontend origin when the two apps run on different origins.

## Pages

- `/login` and `/signup` provide real backend authentication.
- `/` is the protected Genie chat and restaurant discovery page, with an editable cart panel.
- `/profile` edits the authenticated profile and food preferences.
- `/orders` lists, tracks, and cancels orders when the backend lifecycle permits it.

The access token is kept in `sessionStorage`, attached as a Bearer token by the centralized API client, and cleared on logout or an authorization failure. Chat replies reuse the returned `conversation_id`. The chat shows safe tool activity and exposes explicit order confirmation controls. Order placement always goes through the agent's backend preview and confirmation flow, including the additional high-value confirmation.

## Checks

```powershell
npm test
npm run typecheck
npm run build
```
