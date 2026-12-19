# ArogyaMitra – System Architecture (Stage 1)

## 1. High-Level Overview

ArogyaMitra uses a decoupled full-stack architecture:

- **Frontend (`frontend/`)**: Next.js (App Router) + React + TypeScript + Tailwind CSS + Lucide Icons.
  - Mobile-first, responsive single codebase for desktop, tablet, and mobile (PWA-ready in Stage 2).
  - Communicates with the FastAPI backend over REST/SSE (Server-Sent Events for streaming in Stage 3).
  - Integrates with Supabase Auth for user sessions and cross-device synchronization.

- **Backend (`backend/`)**: Python FastAPI.
  - Modular layout: `api/`, `core/`, `models/`, `schemas/`, `services/`, `rag/`, `utils/`.
  - Validates requests with Pydantic, verifies Supabase JWTs, and enforces user-level isolation.
  - Hosts AI orchestration, RAG retrieval, document OCR/PDF extraction, and voice processing endpoints.

- **Database & Auth (`Supabase`)**:
  - **PostgreSQL + pgvector**: Stores user profiles, conversations, messages, user health context/memory, document metadata, and medical knowledge embeddings.
  - **Supabase Auth**: Email/password and OAuth authentication with Row Level Security (RLS) so each user's data is strictly isolated.

## 2. Paid vs. Free / Open-Source Services

| Component | Free / Open-Source Option | Paid / API-Key Option |
|---|---|---|
| Frontend | Next.js, React, Tailwind CSS, Lucide | Hosting (Vercel free tier / self-host) |
| Backend | FastAPI, Python, Pydantic, PyMuPDF, Tesseract OCR | Hosting (Render/Railway/VPS) |
| Database & Auth | Supabase Free Tier (PostgreSQL + pgvector + Auth) | Supabase Pro (if scaling beyond free limits) |
| LLM & Embeddings | Local/open models (e.g., Ollama, sentence-transformers) | OpenAI / Gemini / Anthropic API (pay-per-token) |
| Voice (STT/TTS) | Web Speech API / Whisper (local) / Edge TTS | Cloud STT/TTS APIs (e.g., OpenAI Whisper API) |

## 3. Stage 1 Verification Scope

In Stage 1, we establish:
1. FastAPI `/health` endpoint reporting API status and Supabase connectivity.
2. Initial Supabase SQL schema (`docs/supabase_schema.sql`) ready for deployment.
3. Next.js frontend displaying the ArogyaMitra identity and live backend/database health status.
