# Atlas web client (Next.js 14)

Chat UI for the Spring Boot gateway. Next.js route handlers act as a backend-for-frontend:
the gateway API key stays on the server and the browser never talks to the gateway directly.

```bash
cp .env.example .env.local
npm install && npm run dev        # http://localhost:3000
```
Needs the gateway on `GATEWAY_URL` (see root `docker compose up`).
