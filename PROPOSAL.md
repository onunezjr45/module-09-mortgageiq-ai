# MortgageIQ AI — Capstone proposal

**Oscar Nunez Jr. | Coding Temple Module 9**

## Problem and objective
Mortgage professionals often navigate disconnected loan records and reference material. MortgageIQ AI demonstrates a local, authenticated workflow combining a synthetic loan pipeline, educational mortgage reference search, and an explainable RAG assistant. The project focuses on software engineering, not underwriting or mortgage advice.

## Users and scope
A portfolio reviewer or student can register an account, create fictitious borrower aliases, add and update sample loans, view pipeline aggregates, run an illustrative payment calculation, and ask educational questions with citations. Each account can access only its own records. The shared reference corpus contains original educational notes, not client data. No credit decisions, borrower eligibility scoring, loan recommendations, actual applications, or external lender integrations are included.

## Success criteria
- FastAPI with validated schemas, JWT authentication and account-scoped CRUD.
- SQLAlchemy relational tables for users, borrowers and loans; foreign keys and unique handles.
- Sentence-transformers + persistent cosine ChromaDB + local Ollama generation.
- Streamlit login, dashboard, borrower and loan management, calculator and cited chat.
- Docker Compose with three services, named volumes and environment configuration.
- At least five passing automated tests, reproducible instructions, and live demonstration.
- No real PII, secrets, or proprietary employer material.

## Milestones
Proposal and architecture → API and tests → RAG integration → UI → containers and CI → live verification and presentation.
