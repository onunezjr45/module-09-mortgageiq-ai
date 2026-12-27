# MortgageIQ AI

**Coding Temple Module 9 — Final software engineering capstone | Oscar Nunez Jr.**

[![MortgageIQ CI](https://github.com/onunezjr45/module-09-mortgageiq-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/onunezjr45/module-09-mortgageiq-ai/actions/workflows/ci.yml)

A local, authenticated mortgage CRM demonstration combining a searchable fictional contact directory, a loan pipeline, a persistent follow-up planner, an illustrative amortization calculator, and a source-grounded educational assistant. This is a portfolio application, not a lender, underwriting system, eligibility tool, or financial advisor. **Use synthetic data only.**

## Technical toolbox
| Layer | Technology |
|---|---|
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | SQLAlchemy, SQLite, four related tables |
| Security | salted scrypt, signed two-hour JWTs, account-scoped authorization |
| AI | sentence-transformers (all-MiniLM-L6-v2), ChromaDB, Ollama (llama3.2:1b) |
| UI | Streamlit, Plotly, requests |
| Infrastructure | Docker Compose, named volumes, GitHub Actions, pytest |

## Architecture

MortgageIQ AI uses three Docker Compose services on one private application network. ChromaDB is embedded in the FastAPI backend; it is not a fourth service. The local Ollama model runs in its own container, not on the Windows host.

```mermaid
flowchart LR
    U["Browser / user"] <-->|"HTTP :8502"| F
    subgraph N["Docker Compose network"]
      F["Streamlit frontend :8501"]
      subgraph BE["FastAPI backend container :8000"]
        B["API + JWT auth"]
        E["Sentence Transformers"]
        R["RAG orchestration"]
        B --> E
        E --> R
        B <-->|"SQLAlchemy"| S["SQLite"]
        R <-->|"vector search"| C["Embedded ChromaDB"]
      end
      O["Ollama :11434"]
      F <-->|"HTTP + bearer JWT<br/>http://backend:8000"| B
      R <-->|"HTTP /api/chat<br/>http://ollama:11434"| O
    end
    S --- V1[("backend_data volume")]
    C --- V1
    E --- V2[("embedding_cache volume")]
    O --- V3[("model_data volume")]
```

The browser accesses Streamlit at `http://localhost:8502`. Swagger and health checks are available at `http://localhost:8002/docs` and `http://localhost:8002/health`. Both host ports bind to loopback only. Ollama has no published host port.

### RAG data flow

```mermaid
sequenceDiagram
    actor U as User
    participant F as Streamlit
    participant B as FastAPI
    participant E as Sentence Transformers
    participant C as ChromaDB (embedded)
    participant O as Ollama
    U->>F: Enter a mortgage education question
    F->>B: POST /knowledge/ask + bearer JWT
    B->>B: Validate JWT and Pydantic Ask
    B->>E: Embed question
    E-->>B: Normalized vector
    B->>C: Retrieve up to 3 passages
    C-->>B: Text, source metadata, cosine distances
    B->>B: Filter by distance and build prompt
    alt Relevant context exists
      B->>O: POST /api/chat (system + context + question)
      O-->>B: Generated text
      B->>B: Validate citation labels and length
    else No relevant context
      B->>B: Return no-context fallback without generation
    end
    B-->>F: Answer, sources, confidence, warnings
    F-->>U: Render answer and expandable evidence
```

Ingestion is separate: authenticated `POST /knowledge/index` loads the 10 bundled text files, splits them into 22 paragraph chunks, generates normalized embeddings, and upserts text and metadata to a content-fingerprinted persistent cosine-distance collection. No borrower or loan records are ingested. The confidence score describes retrieval strength, not factual certainty.

### Database schema

```mermaid
erDiagram
    USERS ||--o{ BORROWERS : owns
    BORROWERS ||--o{ LOANS : has
    BORROWERS ||--o{ FOLLOW_UPS : schedules
    USERS {
      int id PK
      string username UK
      string password_hash
    }
    BORROWERS {
      int id PK
      int user_id FK
      string alias
    }
    LOANS {
      int id PK
      int borrower_id FK
      int amount_dollars
      string purpose
      string stage
    }
    FOLLOW_UPS {
      int id PK
      int borrower_id FK
      string title
      date due_date
      bool completed
    }
```

| SQLAlchemy model / table | Field | SQLAlchemy type | Constraint or purpose |
|---|---|---|---|
| User / users | id | Integer | Primary key |
| | username | String(40) | Unique, indexed, normalized to lowercase |
| | password_hash | String(250) | Salted scrypt hash; never returned |
| Borrower / borrowers | id | Integer | Primary key |
| | user_id | Integer | Indexed FK → users.id |
| | alias | String(80) | Fictional borrower name |
| Loan / loans | id | Integer | Primary key |
| | borrower_id | Integer | Indexed FK → borrowers.id |
| | amount_dollars | Integer | Hypothetical principal; API validates 1,000–10,000,000 |
| | purpose | String(20) | API allows purchase or refinance |
| | stage | String(25) | API allows new, processing, review, closed or withdrawn |
| FollowUp / follow_ups | id | Integer | Primary key |
| | borrower_id | Integer | Indexed FK → borrowers.id |
| | title | String(160) | Fictional follow-up description |
| | due_date | Date | Task due date |
| | completed | Boolean | Defaults to false |

One user owns zero or more borrowers. One borrower belongs to one user and can have zero or more loans and follow-ups. Loan and follow-up ownership is checked through the borrower join. Foreign keys are enabled in SQLite. All rows use the mapped non-nullable columns; primary keys are generated by the database. Application-level validation handles workflow values rather than implying database CHECK constraints exist.

### Docker Compose service plan

| Service | Build / image | Network and startup | Named volumes |
|---|---|---|---|
| backend | `./backend/Dockerfile`, Python 3.11 slim | Internal :8000; host 127.0.0.1:8002; waits for Ollama's service health; HTTP health check | backend_data, embedding_cache |
| frontend | `./frontend/Dockerfile`, Python 3.11 slim | Internal :8501; host 127.0.0.1:8502; starts after backend starts; Streamlit health check | None |
| ollama | `ollama/ollama:latest` | Internal :11434; no host port; startup script pulls model if absent; health check uses ollama list | model_data |

```mermaid
flowchart TB
    V1[("backend_data → /app/data")]
    V1 --> SQL["mortgageiq.sqlite"]
    V1 --> CH["chroma/ persistent embeddings"]
    V1 --> KEY["jwt.key (if generated locally)"]
    V2[("embedding_cache → /home/appuser/.cache/huggingface")]
    V2 --> EMB["Downloaded embedding model"]
    V3[("model_data → /root/.ollama")]
    V3 --> MODEL["Downloaded llama3.2:1b model"]
```

Compose injects `API_URL=http://backend:8000`, `OLLAMA_URL=http://ollama:11434`, `DATA_DIR=/app/data`, `MODEL_NAME=llama3.2:1b`, `EMBEDDING_MODEL=all-MiniLM-L6-v2` and `MAX_DISTANCE=0.55` by default. Optional `JWT_SECRET` must be kept private; otherwise a persistent random signing key is generated. See `.env.example` for configurable values.

Startup: `docker compose up --build -d`. Use `docker compose ps` and `GET /health` to confirm service/model availability. Container health does not guarantee successful generation on memory-constrained hardware. `docker compose down` preserves named volumes; do not use `-v` unless intentionally deleting data.


See [architecture design](ARCHITECTURE.md) and [project proposal](PROPOSAL.md).

## Prerequisites
- Docker Desktop or Docker Engine with Compose and Git.
- Internet access on first run to build images and download the model and embeddings.
- Ollama runs inside Docker; no host installation or cloud API key is needed.
- Python 3.11 is used by both Dockerfiles; a host Python is only needed to run local tests or the smoke test outside containers.
- Allow sufficient Docker memory for CPU inference; stop unrelated AI stacks on constrained machines.

## Setup on Windows (Docker Desktop)
Download or clone the repository. Start Docker Desktop. Stop other AI workloads if memory is limited. First startup may need several GB and an internet connection for package and model downloads.

```powershell
git clone https://github.com/onunezjr45/module-09-mortgageiq-ai.git
cd module-09-mortgageiq-ai
docker compose up --build -d
docker compose ps
```

The defaults work without a .env file. Optional: copy .env.example to .env, then customize the settings. A random signing key is generated in persistent storage unless JWT_SECRET is provided. Never commit secrets or data.

Ollama attempts to download llama3.2:1b once. Follow logs; health may be degraded while the model downloads. If a pull fails:
```powershell
docker compose logs --tail 40 ollama
docker compose exec ollama ollama pull llama3.2:1b
curl.exe -i http://localhost:8002/health
```

## Usage guide

Open http://localhost:8502 (UI) and http://localhost:8002/docs (Swagger).
Register a new demo account with a unique username and a unique password of at least 12 characters; sign in. Create a fictional borrower alias, add a hypothetical loan, and update its stage. View the CRM Overview metrics and stage cards, search the Contacts directory, and schedule a fictional callback in Follow-ups. Mark it complete and verify it remains saved on refresh. Then open Calculator. In Knowledge assistant, click Index educational references, wait for completion, and ask: "What is the principal of a loan?" Expand retrieved passages. If the small LLM fails citation validation, the app refuses rather than fabricating a citation; inspect the evidence. Try “What is an FHA loan?” and check for 07_fha_loans.txt. The expanded reference corpus also covers VA, USDA and conventional loans, with official source links in each program note. These are educational summaries, not up-to-date underwriting rules or individual eligibility advice. Re-index after changing versions. Try an unrelated question and review the outcome.

## API endpoint design

All requests use HTTP. Authenticated endpoints require `Authorization: Bearer <token>`. Request models and response models below refer to `backend/schemas.py`; typed path IDs are integer values. The public status endpoints declare RootView and HealthView response models; DELETE returns no content.

| Method | Endpoint | Description | Request body / path | Response | Auth |
|---|---|---|---|---|---|
| GET | `/` | API identity | None | RootView (200) | No |
| GET | `/health` | Read service readiness | None | HealthView (200/503) | No |
| POST | `/auth/register` | Create demo account | Credentials | UserView (201) | No |
| POST | `/auth/login` | Verify credentials and issue JWT | Credentials | Token (200) | No |
| GET | `/me` | Read current user profile | None | UserView (200) | JWT |
| GET | `/borrowers` | List owned borrowers | None | list[BorrowerView] (200) | JWT |
| POST | `/borrowers` | Create borrower alias | BorrowerCreate | BorrowerView (201) | JWT |
| GET | `/loans` | List owned loans | None | list[LoanView] (200) | JWT |
| POST | `/loans` | Create hypothetical loan | LoanCreate | LoanView (201) | JWT |
| PATCH | `/loans/{loan_id}` | Change loan stage | loan_id: int; LoanUpdate | LoanView (200) | JWT |
| DELETE | `/loans/{loan_id}` | Delete owned loan | loan_id: int | No body (204) | JWT |
| GET | `/follow-ups` | List owned follow-ups | None | list[FollowUpView] (200) | JWT |
| POST | `/follow-ups` | Schedule follow-up | FollowUpCreate | FollowUpView (201) | JWT |
| PATCH | `/follow-ups/{task_id}` | Update completion status | task_id: int; FollowUpUpdate | FollowUpView (200) | JWT |
| DELETE | `/follow-ups/{task_id}` | Delete owned follow-up | task_id: int | No body (204) | JWT |
| GET | `/dashboard` | Summarize account pipeline | None | Dashboard (200) | JWT |
| POST | `/calculator` | Calculate illustrative payment | PaymentRequest | PaymentResponse (200) | JWT |
| POST | `/knowledge/index` | Index reference notes | None | KnowledgeStats (200) | JWT |
| GET | `/knowledge/stats` | Read corpus statistics | None | KnowledgeStats (200) | JWT |
| POST | `/knowledge/ask` | Generate grounded answer | Ask | Answer (200) | JWT |

**Pydantic contract summary**

- RootView: application, status, docs. HealthView: status, database, chromadb, ollama, model.

- Credentials: username and password; username 3–40 alphanumeric/underscore characters, password 12–128 characters. Token: access_token and token_type. UserView: id, username.
- BorrowerCreate: alias (1–80 characters). BorrowerView adds id.
- LoanCreate: borrower_id, amount_dollars, purpose and stage. LoanView adds id. LoanUpdate: stage.
- FollowUpCreate: borrower_id, title and due_date. FollowUpView adds id and completed. FollowUpUpdate: completed (boolean).
- Dashboard: borrower_count, loan_count, total_amount_dollars and stages.
- PaymentRequest: principal, annual_rate_percent, years. PaymentResponse: monthly_principal_interest, total_interest, note.
- Ask: question (1–800 characters). Answer: answer, sources (label, source_file, chunk_index, text, distance), confidence and warnings. KnowledgeStats: documents, chunks, model.

Common errors: 401 for missing or invalid credentials, 404 for absent or other-account records, 409 for a duplicate username, 422 for invalid inputs, and 503 for unavailable knowledge services. Input validation errors return safe field locations and error types without echoing submitted values (including passwords). Use Swagger at `http://localhost:8002/docs` to inspect the generated OpenAPI schemas.


## Engineering practices demonstrated
- Separate API, persistence, schema, security, math, RAG and UI layers.
- Database foreign keys, unique usernames, transaction handling and authorization checks.
- Salted password hashing, token expiration, loopback bindings, non-root Python containers.
- Strict Pydantic input validation and HTTP 401/404/409/422/503 handling.
- Content-fingerprinted ChromaDB collection, normalized embeddings and cosine threshold.
- Context-only prompts, no-context fallback, citation-label/length validation, evidence display.
- Separate development configuration, Docker dependency caching, persistent volumes.
- Automated API tests using real temporary SQLite databases and mocked RAG dependencies.
- GitHub Actions checks tests and builds both Docker images.

## Testing and verification

Latest local automated run: **49 passed (39 backend, 10 frontend/HTTP-adapter cases)**. Backend tests cover actual temporary SQLite and JWT-protected endpoints with mocked model/retrieval services; the RAG contract test uses a real source passage and deterministic mock generation. Tests also cover credential redaction, connection failures, 401/422/503 messages and timeouts.

Automated verification includes backend API tests and Streamlit UI tests with a mocked HTTP adapter. UI coverage includes login, all six workspace pages, calculator submission and reruns, and follow-up scheduling. This exercises real API requests against real temporary SQLite databases, hashing, JWTs, account isolation, calculation and RAG guardrail logic; Ollama and ChromaDB are simulated in API tests. CI is independently visible in Actions. The pinned direct test and frontend dependencies were checked against pip freeze in the workspace; the full production dependency set and Docker rebuild still require CI or target-machine verification. Docker builds and live model/UI execution must be verified on the target machine. The earlier live API smoke test completed after stopping other AI workloads; the CRM additions require a fresh browser and persistence check.

```powershell
python -m pip install -r backend/requirements-test.txt
python -m pytest backend/tests -v
python -m pip install -r frontend/requirements.txt
cd frontend
python -m pytest test_ui.py -v
cd ..
```

After all services are ready:
```powershell
python smoke_test.py
```
This runs actual health, JWT login, synthetic record creation, stage update, dashboard, calculator, ChromaDB ingestion and RAG generation. It creates a new synthetic account and records per run and does not print its password/token. Review answer quality and source citations manually. The script does not test the browser.

To stop:
```powershell
docker compose down
```
Named volumes are preserved. Do not use -v unless you deliberately want to erase demo data and models.

## Rubric
| Category | Evidence |
|---|---|
| Technical completeness (25) | 20 endpoints, four related SQLAlchemy tables, JWT, Pydantic, Compose |
| Code quality (15) | modular Python code, validation, tests and CI |
| AI integration (20) | local RAG, ten reference text files/22 chunks, citations and guardrails |
| UX (15) | sign-in, searchable contacts, pipeline and follow-up management, charts, calculator, reference chat |
| Documentation (15) | README, architecture, proposal, requirements, .env.example |
| Presentation (10) | [five-minute demo guide](PRESENTATION.md) |

## Design decisions
- Paragraph chunks preserve short standalone definitions; the corpus has ten files and 22 chunks.
- MiniLM embeddings and a 0.55 cosine-distance cutoff provide a configurable starting point, not a calibrated reliability guarantee.
- The small local llama3.2:1b model avoids hosted inference cost and is suitable for this educational demo, though quality and RAM constraints remain.
- SQLite and named volumes simplify local persistence. Account records never enter the shared retrieval corpus.
- To inspect the full installed production dependencies after building, run `docker compose exec backend python -m pip freeze` and `docker compose exec frontend python -m pip freeze`. For real deployment, pin the resolved environment and review security advisories.

## Limitations
Educational local prototype, not a production financial service. No email/SMS sending, real CRM customer records, actual mortgage recommendations, underwriting, rate feed, approval decisions, credit processing, or real PII. No public deployment, HTTPS, rate limiting, account recovery, or production-grade audit logging. Shared bundled corpus index, no arbitrary document uploads. Citation syntax cannot prove a factual claim; local models can still fail or refuse. Chat history is UI-session-only, and each question is independent. Model/embedding downloads require internet connectivity; data used for inference stays within the local stack after downloads. The first-run empty-volume model provisioning needs a live test.
