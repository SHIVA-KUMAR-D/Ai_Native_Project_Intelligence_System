# Ai_Native_Project_Intelligence_System

## Local development

The PostgreSQL service uses `pgvector/pgvector:pg16` and publishes port `5434`
to avoid colliding with other local PostgreSQL containers. Its initial schema is
loaded from [`docs/schema.sql`](docs/schema.sql).

Before the first start, create the ignored repository-root `.env` with
`POSTGRES_USER` and a strong `POSTGRES_PASSWORD`. Configure the same credentials
in `backend/.env`'s `DATABASE_URL`; neither file should be committed.

1. Start PostgreSQL from the repository root:

   ```powershell
   docker compose up -d
   ```

2. Install backend dependencies and apply the migration:

   ```powershell
   cd backend
   python -m pip install -r requirements.txt
   python -m app.migrate
   ```

3. Set a valid `GEMINI_API_KEY` and `GEMINI_MODEL` in the ignored
   `backend/.env`, then seed the local demo and start FastAPI:

   ```powershell
   python -m app.seed
   python -m uvicorn app.main:app --reload --port 8001
   ```

   Use an API key created in Google AI Studio, not an OAuth access token or
   service-account credential. Settings load when the backend starts; after
   replacing the key, restart FastAPI and rerun the seed command.

   The seed command creates an idempotent project and indexes its demo content
   with Gemini embeddings. It reports provider errors and does not substitute
   fabricated vectors.

4. Start the Next.js app:

   ```powershell
   cd ../frontend
   npm install
   $env:NEXT_PUBLIC_API_BASE_URL = "http://localhost:8001/api/v1"
   npm run dev
   ```

The backend health check is `http://localhost:8001/health`; interactive API
documentation is at `http://localhost:8001/docs`, and the frontend is at
`http://localhost:3000`.

### Local demo accounts

| Role | Email | Password |
| --- | --- | --- |
| PM | `pm@example.com` | `PM-Demo-2026!` |
| Developer | `developer@example.com` | `Dev-Demo-2026!` |
| Tester | `tester@example.com` | `Test-Demo-2026!` |
| Client | `client@example.com` | `Client-Demo-2026!` |

These seeded credentials are for local demonstrations only. Change them before
using any shared or deployed environment.

### Creating accounts

Use **Register** on the sign-in page. A project manager creates a workspace and
its first project. Once signed in, the PM can issue a one-time invite for a
Developer, Tester, or Client from a project page. Invites can optionally be
email-bound and expire after 1–30 days; the raw code is only shown when created.
Team members choose their matching role and provide the code during registration.
Administrator accounts are provisioned separately and cannot be created through
public registration.