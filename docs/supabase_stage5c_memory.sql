-- ArogyaMitra — Stage 5C: Personal Health Memory Permissions & Metadata Extension
-- Run this script in the Supabase SQL Editor.
-- Non-destructive: preserves all existing tables, rows, and RLS policies.

-- 1. Extend public.user_memory with consent, provenance, category, and expiry metadata
ALTER TABLE public.user_memory
    ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'general'
        CHECK (category IN (
            'condition',
            'allergy',
            'medication',
            'medical_history',
            'preference',
            'report_summary',
            'ongoing_concern',
            'health_goal',
            'general'
        ));

ALTER TABLE public.user_memory
    ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'user_reported'
        CHECK (source_type IN ('user_reported', 'document_extracted', 'ai_summary'));

ALTER TABLE public.user_memory
    ADD COLUMN IF NOT EXISTS confirmed_by_user BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE public.user_memory
    ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;

ALTER TABLE public.user_memory
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

-- 2. Ensure RLS remains enabled
ALTER TABLE public.user_health_context ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_memory ENABLE ROW LEVEL SECURITY;

-- 3. Minimum required table privileges (no anon access granted)
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_health_context TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_memory TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_health_context TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.user_memory TO service_role;

-- 4. Helpful index for active non-expired memories per user
CREATE INDEX IF NOT EXISTS idx_user_memory_user_active
    ON public.user_memory (user_id, is_active, category);
