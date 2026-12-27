# MortgageIQ AI — five-minute capstone presentation

Oscar Nunez Jr. | Coding Temple Module 9

Before recording: run the full stack and smoke test, register a demo account, add one fictional borrower and loan, index the notes, and verify the actual results. Open the README architecture and Actions. Do not claim unperformed checks.

| Time | Show | Narration |
|---|---|---|
| 0:00–1:00 | docker compose up -d, docker compose ps, login screen | “MortgageIQ AI combines my mortgage-domain background with full-stack software engineering. It is a local educational demo, using synthetic loan records only. Docker Compose starts the frontend, API and AI model.” |
| 1:00–2:00 | Register/sign in, fictional alias, add a loan, search Contacts and schedule a follow-up | “The FastAPI backend validates inputs through Pydantic and stores four related entities using SQLAlchemy. A signed JWT identifies the account, and ownership checks prevent another user from accessing its records. The CRM displays a searchable contact directory, persistent follow-up tasks and pipeline metrics.” |
| 2:00–3:00 | Knowledge assistant, index notes, ask ‘What is the principal of a loan?’, expand evidence | “Sentence Transformers embeds the query, ChromaDB retrieves nearby passages, and Ollama generates an answer from the notes. The displayed citations allow users to inspect supporting evidence. Low relevance causes a fallback, and missing or invalid citations trigger a refusal. Retrieval confidence is not accuracy.” |
| 3:00–4:00 | Architecture, Docker Compose, API Swagger | “The browser uses Streamlit, the frontend calls FastAPI, and the API owns both SQLite and ChromaDB. The backend connects to Ollama through Compose service DNS. Volumes preserve data, keys and downloaded models; settings are configurable.” |
| 4:00–5:00 | Test report, Actions, improvement | “My tests exercise account isolation, token validation, API errors, calculation and RAG guardrails. CI checks the application and builds its images. Future improvements include rate limiting, audit logs, more robust evaluation, and secure production deployment. This capstone demonstrates API, database, AI, frontend and deployment engineering.” |
