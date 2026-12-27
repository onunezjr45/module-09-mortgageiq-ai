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
```mermaid
flowchart LR
    U[Browser] --> F[Streamlit :8502 host]
    F -->|JWT + HTTP| B[FastAPI :8002 host]
    B --> S[(SQLite)]
    B --> E[Sentence Transformers]
    E --> C[(ChromaDB)]
    B -->|retrieved notes| O[Ollama]
    O --> B
```

Three services: frontend (internal 8501), backend (internal 8000), Ollama (internal 11434). Host ports 8502 and 8002 avoid CourseAtlas conflicts and bind only to loopback. The internal DNS service names are backend and ollama. SQLite, signing key and ChromaDB persist in backend_data; model and embedding caches use separate volumes. SQLAlchemy relationships: users → borrowers → loans and follow-ups. See [architecture and schema](ARCHITECTURE.md) and [project proposal](PROPOSAL.md).

## Run on Windows (Docker Desktop)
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

Open http://localhost:8502 (UI) and http://localhost:8002/docs (Swagger).
Register a new demo account with a unique username and a unique password of at least 12 characters; sign in. Create a fictional borrower alias, add a hypothetical loan, and update its stage. View the CRM Overview metrics and stage cards, search the Contacts directory, and schedule a fictional callback in Follow-ups. Mark it complete and verify it remains saved on refresh. Then open Calculator. In Knowledge assistant, click Index educational references, wait for completion, and ask: "What is the principal of a loan?" Expand retrieved passages. If the small LLM fails citation validation, the app refuses rather than fabricating a citation; inspect the evidence. Try “What is an FHA loan?” and check for 07_fha_loans.txt. The expanded reference corpus also covers VA, USDA and conventional loans, with official source links in each program note. These are educational summaries, not up-to-date underwriting rules or individual eligibility advice. Re-index after changing versions. Try an unrelated question and review the outcome.

## API
| Method | Endpoint | Auth |
|---|---|---|
| GET | /, /health | No |
| POST | /auth/register, /auth/login | No |
| GET | /me | JWT |
| GET, POST | /borrowers | JWT |
| GET, POST | /loans | JWT |
| PATCH, DELETE | /loans/{loan_id} | JWT |
| GET, POST | /follow-ups | JWT |
| PATCH, DELETE | /follow-ups/{task_id} | JWT |
| GET | /dashboard | JWT |
| POST | /calculator | JWT |
| POST | /knowledge/index, /knowledge/ask | JWT |
| GET | /knowledge/stats | JWT |

Login returns a bearer JWT. In Swagger use Authorize and paste the token. User IDs are derived from the verified token, not supplied by callers. No real credit, identity, or financial account fields exist.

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

## Verification
Automated verification includes backend API tests and Streamlit UI tests with a mocked HTTP adapter. UI coverage includes login, all six workspace pages, calculator submission and reruns, and follow-up scheduling. This exercises real API requests against real temporary SQLite databases, hashing, JWTs, account isolation, calculation and RAG guardrail logic; Ollama and ChromaDB are simulated in API tests. CI is independently visible in Actions. Docker builds and live model/UI execution must be verified on the target machine. The earlier live API smoke test completed after stopping other AI workloads; the CRM additions require a fresh browser and persistence check.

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

## Limitations
Educational local prototype, not a production financial service. No email/SMS sending, real CRM customer records, actual mortgage recommendations, underwriting, rate feed, approval decisions, credit processing, or real PII. No public deployment, HTTPS, rate limiting, account recovery, or production-grade audit logging. Shared bundled corpus index, no arbitrary document uploads. Citation syntax cannot prove a factual claim; local models can still fail or refuse. Chat history is UI-session-only, and each question is independent. Model/embedding downloads require internet connectivity; data used for inference stays within the local stack after downloads. The first-run empty-volume model provisioning needs a live test.
