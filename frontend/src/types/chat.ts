export type Language = "en" | "te";

export type ActiveSection = "chat" | "profile" | "reports" | "settings";

export interface RagSource {
  title: string;
  source_name: string;
  source_url: string;
  license: string;
  similarity: number;
}

export interface ChatAttachment {
  id: string;
  name: string;
  size: number;
  type: string;
  documentId?: string;
  uploadStatus?:
    | "selected"
    | "uploading"
    | "completed"
    | "extracted_text_only"
    | "ocr_unavailable"
    | "failed"
    | "error";
  errorMessage?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system-notice";
  content: string;
  timestamp: string;
  attachments?: ChatAttachment[];
  sources?: RagSource[];
  reportPagesReferenced?: number[];
  isError?: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  language: Language;
  updatedAt: string;
  messages: ChatMessage[];
  attachedDocumentId?: string | null;
}

export interface HealthProfileData {
  fullName: string;
  ageGroup: string;
  bloodGroup: string;
  conditions: string[];
  allergies: string[];
  medications: string[];
  consentGiven: boolean;
}

export interface ExtractedPage {
  page_number: number;
  extraction_method: "pdf_text" | "ocr" | "unavailable";
  text: string;
  warning?: string | null;
}

export interface LabTestResult {
  test_name: string;
  observed_value?: string | null;
  unit?: string | null;
  reference_range?: string | null;
  abnormal_flag?: string | null;
  page_number?: number | null;
}

export interface StructuredReportData {
  patient_name?: string | null;
  report_date?: string | null;
  facility_name?: string | null;
  test_results: LabTestResult[];
  observations: string[];
  ocr_disclaimer: string;
}

export interface DocumentRecord {
  document_id: string;
  user_id: string;
  file_name: string;
  file_type: string;
  storage_path: string;
  processing_status:
    | "completed"
    | "extracted_text_only"
    | "ocr_unavailable"
    | "failed";
  page_count: number;
  pages: ExtractedPage[];
  structured_data: StructuredReportData;
  created_at: string;
  processed_at?: string | null;
}

export interface UploadedReportItem {
  id: string;
  fileName: string;
  fileType: string;
  fileSize: number;
  uploadedAt: string;
  status:
    | "selected"
    | "uploading"
    | "completed"
    | "extracted_text_only"
    | "ocr_unavailable"
    | "failed"
    | "error";
  documentId?: string;
  errorMessage?: string;
  record?: DocumentRecord;
  rawFile?: File;
}
