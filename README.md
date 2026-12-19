# ArogyaMitra – AI-Powered Healthcare Companion

**Tagline:** *Your Intelligent Health Companion.*

ArogyaMitra is a full-stack, cross-device AI healthcare companion combining Telugu identity with modern AI technology. It is designed to help students, working professionals, parents, and senior citizens understand their health, medical reports, prescriptions, and general health questions in both English and Telugu.

> **Medical Disclaimer:** ArogyaMitra is an educational healthcare assistant and is **not** a replacement for professional medical advice, diagnosis, or treatment.

---

## Project Structure

```
ArogyaMitra/
├── frontend/          # Next.js (App Router, TypeScript, Tailwind CSS, Lucide Icons)
├── backend/           # Python FastAPI REST API + RAG + Document/Voice services
│   ├── app/
│   │   ├── api/       # API route handlers
│   │   ├── core/      # Config, security, Supabase client
│   │   ├── models/    # Domain / DB models
│   │   ├── schemas/   # Pydantic request/response schemas
│   │   ├── services/  # Business logic (LLM, memory, docs, voice)
│   │   ├── rag/       # Medical knowledge ingestion & pgvector retrieval
│   │   └── utils/     # Helpers & logging
│   └── requirements.txt
├── docs/              # Architecture & Stage documentation
├── .gitignore
└── README.md
```

---

## Development Stages

- **Stage 1 – Foundation** (Current): Project setup, FastAPI + Next.js initialization, Supabase configuration, frontend-backend health check, DB connectivity check.
- **Stage 2 – UI/UX**: Responsive mobile-first chatbot interface.
- **Stage 3 – AI Integration**: Configurable LLM API, streaming, conversational context.
- **Stage 4 – Medical RAG**: Permitted medical knowledge ingestion (WHO, MedlinePlus, PMC OA) + pgvector search.
- **Stage 5 – Memory**: Persistent conversation history & user-controlled health memory with RLS.
- **Stage 6 – Safety & Multilingual**: Healthcare safety guardrails + English & Telugu support.
- **Stage 7 – Testing & Deployment**: End-to-end testing, security audit, production deployment.

---

## Quick Start (Stage 1)

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Fill in your Supabase credentials in backend\.env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
copy .env.local.example .env.local
# Ensure NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) to view the Stage 1 Foundation status dashboard.
