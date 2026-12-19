import { DocumentRecord, Language, RagSource } from "@/types/chat";

export interface HealthStatus {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  database_status: "connected" | "not_configured" | "error";
  database_detail: string;
  timestamp: string;
}

export interface ChatApiRequest {
  message: string;
  conversation_id?: string | null;
  language?: Language | "te_en" | "auto";
  history?: { role: "user" | "assistant"; content: string }[];
  accessToken?: string | null;
}

export interface ChatApiResponse {
  conversation_id: string;
  response: string;
  status: "success";
  persisted: boolean;
  model: string;
  sources?: RagSource[];
}

export interface SavedConversationSummary {
  id: string;
  title: string;
  language: Language;
  created_at: string;
  updated_at: string;
}

export interface DocumentAskApiResponse {
  document_id: string;
  answer: string;
  model: string;
  sources: RagSource[];
  report_pages_referenced: number[];
}

export interface TestAnalysisItem {
  test_name: string;
  observed_value?: string | null;
  unit?: string | null;
  reference_range?: string | null;
  original_abnormal_flag?: string | null;
  range_assessment:
    | "below_reference_range"
    | "within_reference_range"
    | "above_reference_range"
    | "uninterpretable";
  explanation: string;
  clinical_context: string;
  limitations: string[];
  page_number?: number | null;
  sources: RagSource[];
}

export interface ReportAnalysisApiResponse {
  document_id: string;
  language: Language;
  report_overview: string;
  total_tests: number;
  within_reference_range_count: number;
  outside_reference_range_count: number;
  uninterpretable_count: number;
  test_analyses: TestAnalysisItem[];
  report_observations: string[];
  missing_information: string[];
  questions_for_healthcare_professional: string[];
  safety_disclaimer: string;
  analysis_timestamp: string;
  cached: boolean;
}

export interface PrescriptionMedicineItem {
  medicine_name_as_written?: string | null;
  normalized_medicine_name?: string | null;
  brand_name?: string | null;
  generic_name?: string | null;
  strength?: string | null;
  dosage_form?: string | null;
  prescribed_dose?: string | null;
  route?: string | null;
  frequency?: string | null;
  duration?: string | null;
  timing_instructions?: string | null;
  special_instructions?: string | null;
  extraction_confidence: "high" | "medium" | "low";
  field_confidence?: Record<string, "high" | "medium" | "low">;
  source_page?: number | null;
  source_text?: string | null;
  verification_warnings: string[];
}

export interface MedicineCandidateMatch {
  brand_name?: string | null;
  generic_name: string;
  active_ingredients: string[];
  strength?: string | null;
  similarity_score: number;
  reason: string;
  source_name: string;
}

export interface MedicineInfoItem {
  query: string;
  found: boolean;
  verification_status?: "verified" | "possible_match" | "unable_to_identify";
  original_extracted_name?: string | null;
  normalized_name?: string | null;
  verified_brand_name?: string | null;
  verified_generic_name?: string | null;
  active_ingredients?: string[];
  strength?: string | null;
  dosage_form?: string | null;
  brand_names: string[];
  manufacturer?: string | null;
  category?: string | null;
  approved_uses?: string | null;
  how_it_works?: string | null;
  precautions?: string | null;
  common_side_effects?: string | null;
  interaction_warnings?: string | null;
  storage_information?: string | null;
  source_name?: string | null;
  source_url?: string | null;
  verification_date?: string | null;
  match_confidence?: "high" | "medium" | "low";
  candidate_matches?: MedicineCandidateMatch[];
  localized_summary: string;
  safety_disclaimer: string;
}

export interface PrescriptionExtractionApiResponse {
  prescription: {
    document_id: string;
    document_type: string;
    classification_confidence: "high" | "medium" | "low";
    recognition_status:
      | "recognized"
      | "partially_recognized"
      | "needs_verification"
      | "unreadable"
      | "not_a_prescription";
    requires_user_confirmation: boolean;
    prescription_date?: string | null;
    prescriber_name?: string | null;
    facility_name?: string | null;
    medicines: PrescriptionMedicineItem[];
    allergies_or_warnings: string[];
    missing_or_unclear_fields: string[];
    unreadable_or_uncertain_sections?: string[];
    verification_warnings: string[];
    extraction_disclaimer: string;
  };
  instruction_explanations: string[];
  medicine_info: MedicineInfoItem[];
  interaction_notice: string;
  language: Language;
  analysis_timestamp: string;
  cached: boolean;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed with status ${response.status}`;
    throw new Error(detail);
  }
  return data as T;
}

export async function fetchBackendHealth(): Promise<HealthStatus> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  return parseJsonOrThrow<HealthStatus>(response);
}

export async function sendChatMessage(
  payload: ChatApiRequest
): Promise<ChatApiResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  if (payload.accessToken) {
    headers.Authorization = `Bearer ${payload.accessToken}`;
  }

  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      message: payload.message,
      conversation_id: payload.conversation_id || undefined,
      language: payload.language ?? "auto",
      history: payload.history,
    }),
  });
  return parseJsonOrThrow<ChatApiResponse>(response);
}

export async function fetchSavedConversations(
  accessToken: string
): Promise<SavedConversationSummary[]> {
  const response = await fetch(`${API_BASE_URL}/conversations`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    cache: "no-store",
  });
  const data = await parseJsonOrThrow<{
    conversations?: SavedConversationSummary[];
  }>(response);
  return data.conversations ?? [];
}

export async function fetchSavedMessages(
  conversationId: string,
  accessToken: string
): Promise<{
  role: "user" | "assistant";
  content: string;
  sources?: RagSource[];
}[]> {
  const response = await fetch(
    `${API_BASE_URL}/conversations/${encodeURIComponent(conversationId)}/messages`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      cache: "no-store",
    }
  );
  const data = await parseJsonOrThrow<{
    messages?: {
      role: "user" | "assistant";
      content: string;
      sources?: RagSource[];
    }[];
  }>(response);
  return data.messages ?? [];
}

export async function uploadMedicalDocument(
  file: File,
  accessToken: string,
  conversationId?: string | null
): Promise<DocumentRecord> {
  const formData = new FormData();
  formData.append("file", file);
  if (conversationId && !conversationId.startsWith("local-")) {
    formData.append("conversation_id", conversationId);
  }

  const response = await fetch(`${API_BASE_URL}/documents/upload`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
    body: formData,
  });
  return parseJsonOrThrow<DocumentRecord>(response);
}

export async function fetchDocuments(
  accessToken: string
): Promise<DocumentRecord[]> {
  const response = await fetch(`${API_BASE_URL}/documents`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    cache: "no-store",
  });
  const data = await parseJsonOrThrow<{ documents?: DocumentRecord[] }>(
    response
  );
  return data.documents ?? [];
}

export async function deleteDocument(
  documentId: string,
  accessToken: string
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}`,
    {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );
  await parseJsonOrThrow<{ status: string }>(response);
}

export async function askAboutDocument(
  documentId: string,
  question: string,
  language: Language | "te_en" | "auto",
  accessToken: string,
  history?: { role: "user" | "assistant"; content: string }[]
): Promise<DocumentAskApiResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/ask`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({ question, language, history: history ?? [] }),
    }
  );
  return parseJsonOrThrow<DocumentAskApiResponse>(response);
}

export interface SmartAnalyzeApiResponse {
  document_id: string;
  document_type: string;
  classification_confidence: "high" | "medium" | "low";
  workflow: string;
  message: string;
  analysis?: ReportAnalysisApiResponse | null;
  prescription?: PrescriptionExtractionApiResponse | null;
}

export async function smartAnalyzeDocument(
  documentId: string,
  language: Language,
  accessToken: string,
  forceRefresh = false
): Promise<SmartAnalyzeApiResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/smart-analyze`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({ language, force_refresh: forceRefresh }),
    }
  );
  return parseJsonOrThrow<SmartAnalyzeApiResponse>(response);
}

export async function analyzeDocument(
  documentId: string,
  language: Language,
  accessToken: string,
  forceRefresh = false
): Promise<ReportAnalysisApiResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/analyze`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({ language, force_refresh: forceRefresh }),
    }
  );
  return parseJsonOrThrow<ReportAnalysisApiResponse>(response);
}

export async function extractPrescription(
  documentId: string,
  language: Language,
  accessToken: string,
  confirmAsPrescription = false
): Promise<PrescriptionExtractionApiResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/extract-prescription`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({
        language,
        confirm_as_prescription: confirmAsPrescription,
      }),
    }
  );
  return parseJsonOrThrow<PrescriptionExtractionApiResponse>(response);
}

export async function correctPrescriptionMedicines(
  documentId: string,
  corrections: { index: number; corrected_medicine_name: string }[],
  language: Language,
  accessToken: string
): Promise<PrescriptionExtractionApiResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/prescription/correct`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({ language, corrections }),
    }
  );
  return parseJsonOrThrow<PrescriptionExtractionApiResponse>(response);
}

// --- Stage 5C: Personal Health Memory API Helpers ---

export type MemoryCategory =
  | "condition"
  | "allergy"
  | "medication"
  | "medical_history"
  | "preference"
  | "report_summary"
  | "ongoing_concern"
  | "health_goal"
  | "general";

export interface HealthMemoryItem {
  id: string;
  user_id: string;
  category: MemoryCategory;
  memory_key: string;
  memory_value: string;
  source_type: "user_reported" | "document_extracted" | "ai_summary";
  confirmed_by_user: boolean;
  is_active: boolean;
  expires_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface HealthMemorySettings {
  consent_given: boolean;
  memory_enabled: boolean;
  updated_at?: string | null;
}

export async function fetchHealthMemories(accessToken: string): Promise<{
  settings: HealthMemorySettings;
  memories: HealthMemoryItem[];
  total: number;
}> {
  const response = await fetch(`${API_BASE_URL}/memory`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    cache: "no-store",
  });
  return parseJsonOrThrow(response);
}

export async function updateHealthMemoryConsent(
  consentGiven: boolean,
  accessToken: string
): Promise<HealthMemorySettings> {
  const response = await fetch(`${API_BASE_URL}/memory/settings`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ consent_given: consentGiven }),
  });
  return parseJsonOrThrow<HealthMemorySettings>(response);
}

export async function createHealthMemory(
  payload: {
    category: MemoryCategory;
    memory_key: string;
    memory_value: string;
    confirmed_by_user: boolean;
  },
  accessToken: string
): Promise<HealthMemoryItem> {
  const response = await fetch(`${API_BASE_URL}/memory`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({
      ...payload,
      source_type: "user_reported",
    }),
  });
  return parseJsonOrThrow<HealthMemoryItem>(response);
}

export async function updateHealthMemory(
  memoryId: string,
  payload: {
    memory_key?: string;
    memory_value?: string;
    category?: MemoryCategory;
    confirmed_by_user?: boolean;
  },
  accessToken: string
): Promise<HealthMemoryItem> {
  const response = await fetch(
    `${API_BASE_URL}/memory/${encodeURIComponent(memoryId)}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify(payload),
    }
  );
  return parseJsonOrThrow<HealthMemoryItem>(response);
}

export async function deleteHealthMemory(
  memoryId: string,
  accessToken: string
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/memory/${encodeURIComponent(memoryId)}`,
    {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );
  await parseJsonOrThrow<{ status: string }>(response);
}

export async function clearAllHealthMemories(
  accessToken: string
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/memory`, {
    method: "DELETE",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
  });
  await parseJsonOrThrow<{ status: string }>(response);
}
