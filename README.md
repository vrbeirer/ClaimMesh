# ClaimMesh

![A ClaimMesh demo checking two claims in one post and showing the cited evidence](docs/claimmesh-demo.gif)

**ClaimMesh is a multi-agent AI system for fact-checking LinkedIn and X posts.** The Extractor splits a post into claims, the Researcher gathers evidence, and the Verifier drafts a verdict. The Critic can send a claim back for more evidence before ClaimMesh returns a verdict, confidence score, and sources for each claim.

[**Try the live checker**](https://getclaimmesh.vercel.app) · [**Download the Chrome beta**](https://getclaimmesh.vercel.app/claimmesh-beta.zip)

## One post. Two verdicts.

The post in the demo reads “The first crewed Moon landing happened in 1969. Venus is the third planet from the Sun.”

| Claim | Verdict | What the source establishes |
| --- | --- | --- |
| The first crewed Moon landing happened in 1969 | **Verified** | Apollo 11 landed in July 1969. [NASA mission record](https://www.nasa.gov/wp-content/uploads/static/history/alsj/a11/a11ov.html) |
| Venus is the third planet from the Sun | **False** | NASA identifies Venus as the **second** planet. [NASA Venus facts](https://science.nasa.gov/venus/venus-facts/) |

## Inside the four-agent check

Each agent hands a different piece of work to the next. LangGraph runs the review loop for each claim, so the evidence for Apollo 11 can’t settle the claim about Venus.

```mermaid
flowchart LR
    Extract["Extractor<br/>Split the post"] --> Research["Researcher<br/>Find evidence"]
    Research --> Verify["Verifier<br/>Draft a verdict"]
    Verify --> Critic["Critic<br/>Review support"]
    Critic -. "Ask for more evidence" .-> Research
    Critic -->|"Approved"| Card(["Cited verdict"])
    Critic -->|"Retry cap"| Unknown(["Unverified"])
    classDef agent fill:#f6ecda,stroke:#9a6934,color:#251c12,stroke-width:1.5px
    classDef result fill:#e5eee5,stroke:#4a7154,color:#17291f,stroke-width:1.5px
    classDef uncertain fill:#f6e7dd,stroke:#ad6248,color:#352218,stroke-width:1.5px
    class Extract,Research,Verify,Critic agent
    class Card result
    class Unknown uncertain
```

- **Extractor** separates “when did the first crewed landing happen?” from “where is Venus in the planet order?” Each becomes an independent claim. Posts with only opinions can return an empty result. [Extractor code](backend/app/graph/nodes/extractor.py)
- **Researcher** checks the evidence cache, then uses DuckDuckGo and falls back to Tavily. A retry can reuse earlier excerpts and search for the specific detail the critic found missing. [Researcher code](backend/app/graph/nodes/research.py)
- **Verifier** drafts a verdict using the excerpts it received. The backend checks that the model’s citations match URLs in those excerpts. A reliable source that places Venus second is enough to reject “third.” [Verifier code](backend/app/graph/nodes/verifier.py)
- **Critic** asks whether the cited material actually earns the verdict and its confidence. If a source only establishes that Venus is closer to the Sun than Earth, its exact position still needs evidence. The critic can request up to two retries. Claims that reach the cap are returned as **Unverified**. [Critic code](backend/app/graph/nodes/critic.py) · [Review loop](backend/app/graph/graph.py)

## What ClaimMesh remembers

| When this happens | What gets used |
| --- | --- |
| A similar claim comes in | **ChromaDB** looks for an exact match first, then can reuse evidence from a close vector match. It stores search inputs, source excerpts, and their provider. |
| Two people submit the same text | **FastAPI** can join the requests to one running check. It keeps recent results and partial progress in memory for five minutes. |
| A search or extension check uses up part of its allowance | **SQLite** tracks Tavily’s search and evidence budgets and counts checks per verified extension account. |
| A tester signs in | **Supabase Auth** handles Google sign-in, email verification, and sessions. The extension sends a session token, and FastAPI verifies it before a check. |

## Two ways into the same backend

Paste text or a public post URL into the **React site on Vercel**. Or open **ClaimMesh Beta in Chrome** and choose **Check with ClaimMesh** on a LinkedIn or X post. Both entry points call the same **FastAPI service on Render**.

**LangGraph** passes typed results between agents. **Pydantic** validates their shape. **Groq** is the first model provider, with Gemini, OpenRouter, and NVIDIA fallbacks when configured. Render’s free instance uses local storage, so cache entries and counters can reset after a restart. [Backend assembly](backend/app/pipeline.py) · [Model router](backend/app/llm/router.py)

<details>
<summary><strong>Run ClaimMesh locally</strong></summary>

Use Python 3.11 and Node.js. Copy `backend/.env.example` to `backend/.env`, then set `GROQ_API_KEY`. Other provider keys enable fallbacks.

**Backend**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

**Web app** from the repository root in a second terminal

```powershell
cd web
npm ci
npm run dev
```

[Extension packaging, Supabase Auth, and hosting setup](extension/BETA.md)

</details>
