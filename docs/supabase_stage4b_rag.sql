-- ArogyaMitra – Stage 4B: Database Permissions, HNSW Vector Index & Search RPC
-- Run this script in the Supabase SQL Editor.
-- All statements are idempotent and preserve existing tables, records, and RLS policies.

-- 1. Verify pgvector extension & medical_knowledge.embedding column
-- (Optional read-only check; does not recreate the extension)
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';
SELECT column_name, udt_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'medical_knowledge'
  AND column_name = 'embedding';

-- 2. Minimum Required GRANT Permissions (RLS remains enabled)
GRANT USAGE ON SCHEMA public TO authenticated, service_role;

-- medical_knowledge: authenticated users may ONLY read; service_role may ingest
GRANT SELECT ON public.medical_knowledge TO authenticated;
GRANT ALL ON public.medical_knowledge TO service_role;

-- document_uploads: authenticated users may manage only their own rows (via RLS auth.uid() = user_id)
GRANT SELECT, INSERT, UPDATE, DELETE ON public.document_uploads TO authenticated;
GRANT ALL ON public.document_uploads TO service_role;

-- Explicitly ensure anon has no access to medical_knowledge or document_uploads
REVOKE ALL ON public.medical_knowledge FROM anon;
REVOKE ALL ON public.document_uploads FROM anon;

-- 3. HNSW Vector Index (cosine similarity, idempotent)
CREATE INDEX IF NOT EXISTS idx_medical_knowledge_embedding_hnsw
    ON public.medical_knowledge
    USING hnsw (embedding vector_cosine_ops);

-- 4. Similarity Search RPC: match_medical_knowledge
CREATE OR REPLACE FUNCTION public.match_medical_knowledge(
    query_embedding VECTOR(1536),
    match_count INT DEFAULT 5,
    match_threshold FLOAT DEFAULT 0.3
)
RETURNS TABLE (
    id UUID,
    title TEXT,
    source_name TEXT,
    source_url TEXT,
    license TEXT,
    chunk_index INTEGER,
    content TEXT,
    similarity FLOAT
)
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = public, extensions
AS $$
    SELECT
        mk.id,
        mk.title,
        mk.source_name,
        mk.source_url,
        mk.license,
        mk.chunk_index,
        mk.content,
        (1 - (mk.embedding <=> query_embedding))::FLOAT AS similarity
    FROM public.medical_knowledge AS mk
    WHERE mk.embedding IS NOT NULL
      AND (1 - (mk.embedding <=> query_embedding)) >= match_threshold
    ORDER BY mk.embedding <=> query_embedding ASC
    LIMIT LEAST(GREATEST(match_count, 1), 20);
$$;

REVOKE ALL ON FUNCTION public.match_medical_knowledge(VECTOR(1536), INT, FLOAT) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.match_medical_knowledge(VECTOR(1536), INT, FLOAT) TO authenticated, service_role;
