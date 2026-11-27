# ClaimMesh

![ClaimMesh demo showing a post check and the evidence behind its verdicts](docs/claimmesh-demo.gif)

**Check the claims in a post before you share it.** ClaimMesh breaks LinkedIn and X posts into checkable assertions and returns a verdict, confidence score, and source links for each one.

[Open the live checker](https://getclaimmesh.vercel.app) · [Download ClaimMesh Beta for Chrome](https://getclaimmesh.vercel.app/claimmesh-beta.zip)

Paste post text or a public post link into the web checker. In Chrome, load the beta from the ZIP, sign in with Google or verified email, and select **Check with ClaimMesh** on a post. The website includes a four-step installation guide.

## How a check works

The React web app and Chrome extension call a FastAPI service. The extension sends its Supabase session with each check. The backend verifies the session and applies an hourly account limit.

```mermaid
flowchart LR
    Web["React web checker"] --> API["FastAPI"]
    Chrome["Chrome extension"] --> API
    Chrome --> Auth["Supabase Auth"]
    API -->|"Verify extension session"| Auth
    API --> Extract["Extract checkable claims"]
    Extract --> Research["Research one claim"]
    Research <-->|"Find or cache evidence"| Cache["ChromaDB"]
    Research -->|"Search on cache miss"| Search["DuckDuckGo / Tavily"]
    Research --> Verify["Verify against evidence"]
    Verify --> Critique["Review support and confidence"]
    Critique -->|"Evidence gap, up to two retries"| Research
    Critique -->|"Finalize"| Result["Verdict, confidence, and sources"]
    Result -->|"Next claim, if any"| Research
```

1. **Extractor** turns the post into up to 12 factual claims. Predictions and opinions can leave the checker with no claims to verify.
2. **Researcher** looks for cached evidence, then searches with DuckDuckGo and falls back to Tavily. On a retry, it uses the critic’s feedback to target what was missing.
3. **Verifier** assesses the exact claim against the collected excerpts. It keeps citations that match URLs in that evidence.
4. **Critic** reviews whether the evidence justifies the verdict and its confidence. It can send the claim back for up to two retries. If evidence is still insufficient, ClaimMesh returns **Unverified**.

LangGraph coordinates the agents. Structured Pydantic responses keep a claim, its evidence, and its verdict distinct. The model router uses Groq first, with Gemini, OpenRouter, and NVIDIA fallbacks when configured.

## Where data lives

| Store | What ClaimMesh uses it for |
| --- | --- |
| **Supabase Auth** | Google and email accounts, email verification, and sessions. FastAPI checks the signed-in user before accepting an extension check. |
| **ChromaDB** | Evidence reuse. It looks up exact queries by hash and can reuse closely matching evidence through vector search. |
| **SQLite** | Tavily search and evidence budgets in `usage.sqlite3`, plus per-account extension check counts in `beta-usage.sqlite3`. |
| **FastAPI memory** | Joins concurrent requests for the same cleaned text and keeps recent verdicts or partial results for five minutes. |

Vercel hosts the web app. Render hosts FastAPI. The current Render Free instance can lose its local cache and counters when it restarts or redeploys.

## Run locally

Use Python 3.11 and Node.js. Copy `backend/.env.example` to `backend/.env` and set `GROQ_API_KEY`. The other provider keys enable fallbacks.

**Backend**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

**Web app** in a second terminal from the repository root

```powershell
cd web
npm ci
npm run dev
```

See [beta setup](extension/BETA.md) for extension packaging, Supabase Auth, and hosting configuration.
