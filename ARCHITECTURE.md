# Architecture

```mermaid
flowchart LR
    U[Browser] --> F[Streamlit :8501]
    F -->|HTTP + JWT| B[FastAPI :8000]
    B -->|SQLAlchemy| S[(SQLite volume)]
    B --> E[Sentence Transformers]
    E --> C[(ChromaDB cosine volume)]
    B -->|grounded context| O[Ollama :11434]
    O --> B
    B --> F
```

## Data model

```mermaid
erDiagram
    USERS ||--o{ BORROWERS : owns
    BORROWERS ||--o{ LOANS : has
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
```

All loan queries join through borrower ownership. The UI stores its JWT in session state, never in a URL. Passwords are salted scrypt hashes, and JWT claims include expiry and issuer. The signing key is generated into the backend volume when no environment key is provided. SQLite enables foreign keys. No user data is included in retrieval or sent to the model: RAG searches only bundled general education notes. Account-scoped records are never embedded.

## HTTP contracts
Public: GET /, GET /health, POST /auth/register, POST /auth/login.
Authenticated: GET /me, GET/POST /borrowers, GET/POST /loans, PATCH/DELETE /loans/{id}, GET /dashboard, POST /calculator, POST /knowledge/index, GET /knowledge/stats, POST /knowledge/ask.

## Container topology
Three services; Streamlit and FastAPI have loopback-only published ports, Ollama is internal. Named backend volume holds SQLite, signing key and ChromaDB; separate Hugging Face and Ollama volumes persist downloaded models. The model server attempts to provision the selected model automatically. The knowledge index is triggered via the UI and is idempotent for unchanged corpus content.

## Boundaries
Single-worker local demonstration, not production hosting. No rate limiting, email verification, password reset, audit trail, HTTPS, regulatory compliance or actual underwriting. Retrieval labels are heuristic, not factual probabilities. The assistant can refuse and still make mistakes; users should verify cited evidence.
