"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  FileImage,
  FileText,
  Loader2,
  MessageSquare,
  Pill,
  Stethoscope,
  Trash2,
  UploadCloud,
} from "lucide-react";
import {
  PrescriptionExtractionApiResponse,
  ReportAnalysisApiResponse,
} from "@/lib/api";
import { UI_COPY } from "@/lib/i18n";
import { Language, UploadedReportItem } from "@/types/chat";

interface MedicalReportsViewProps {
  reports: UploadedReportItem[];
  language: Language;
  isAuthenticated: boolean;
  activeAnalysis: ReportAnalysisApiResponse | null;
  activePrescription: PrescriptionExtractionApiResponse | null;
  analyzingDocId: string | null;
  onRequireSignIn: () => void;
  onUploadFile: (file: File) => void;
  onRetryUpload: (item: UploadedReportItem) => void;
  onRemoveReport: (item: UploadedReportItem) => void;
  onAskInChat: (documentId: string) => void;
  onAnalyzeReport: (documentId: string) => void;
  onExtractPrescription: (documentId: string, confirmAsRx?: boolean) => void;
}

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

export function MedicalReportsView({
  reports,
  language,
  isAuthenticated,
  activeAnalysis,
  activePrescription,
  analyzingDocId,
  onRequireSignIn,
  onUploadFile,
  onRetryUpload,
  onRemoveReport,
  onAskInChat,
  onAnalyzeReport,
  onExtractPrescription,
}: MedicalReportsViewProps) {
  const t = UI_COPY[language].reports;
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const processFiles = (files: FileList | null) => {
    setValidationError(null);
    if (!files || files.length === 0) return;

    if (!isAuthenticated) {
      onRequireSignIn();
      return;
    }

    for (const file of Array.from(files)) {
      const lower = file.name.toLowerCase();
      const validExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
      const validMime = [
        "application/pdf",
        "image/png",
        "image/jpeg",
      ].includes(file.type);

      if (!validExt && !validMime) {
        setValidationError(
          `Unsupported file '${file.name}'. Only PDF, PNG, JPG, and JPEG are allowed.`
        );
        continue;
      }
      if (file.size === 0) {
        setValidationError(`File '${file.name}' is empty.`);
        continue;
      }
      if (file.size > MAX_UPLOAD_BYTES) {
        setValidationError(`File '${file.name}' exceeds the 10 MB limit.`);
        continue;
      }
      onUploadFile(file);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const renderStatusBadge = (rep: UploadedReportItem) => {
    if (rep.status === "uploading") {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-medium text-teal-700">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          Uploading &amp; processing...
        </span>
      );
    }
    if (rep.status === "completed") {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Processed ({rep.record?.page_count || 1} page(s))
        </span>
      );
    }
    if (rep.status === "extracted_text_only") {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-medium text-teal-700">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Text extracted
        </span>
      );
    }
    if (rep.status === "ocr_unavailable") {
      return (
        <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700">
          <AlertCircle className="h-3.5 w-3.5" />
          OCR unavailable on server
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-rose-600">
        <AlertCircle className="h-3.5 w-3.5" />
        {rep.errorMessage || "Upload or extraction failed"}
      </span>
    );
  };

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
              <FileText className="h-6 w-6" />
            </div>
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-slate-900">{t.title}</h2>
              <p className="text-sm text-slate-500">{t.subtitle}</p>
            </div>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
              isAuthenticated
                ? "bg-emerald-100 text-emerald-800"
                : "bg-amber-100 text-amber-800"
            }`}
          >
            {isAuthenticated
              ? "Private Storage & OCR Ready"
              : "Sign in required to upload"}
          </span>
        </div>

        {/* Upload Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            processFiles(e.dataTransfer.files);
          }}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition sm:p-8 ${
            isDragging
              ? "border-teal-500 bg-teal-50/70"
              : "border-slate-300 bg-white hover:border-teal-400"
          }`}
        >
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-600">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-slate-800">{t.dropTitle}</p>
          <p className="mt-1 text-xs text-slate-500">
            Supports PDF, PNG, JPG, JPEG up to 10 MB (stored privately per user)
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,image/png,image/jpeg,.jpg,.jpeg"
            multiple
            onChange={(e) => {
              processFiles(e.target.files);
              e.target.value = "";
            }}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => {
              if (!isAuthenticated) {
                onRequireSignIn();
              } else {
                fileInputRef.current?.click();
              }
            }}
            className="mt-4 rounded-xl bg-teal-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-teal-700"
          >
            {isAuthenticated ? t.chooseFiles : "Sign In to Upload"}
          </button>
        </div>

        {validationError && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{validationError}</span>
          </div>
        )}

        {/* Uploaded Reports List */}
        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs sm:p-5">
          <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-500">
            {t.selectedTitle} ({reports.length})
          </h3>

          {reports.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-400">
              {t.emptyState}
            </p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {reports.map((rep) => {
                const isImage = rep.fileType.startsWith("image/");
                const isReady =
                  !!rep.documentId &&
                  (rep.status === "completed" ||
                    rep.status === "extracted_text_only");
                const isBusy = analyzingDocId === rep.documentId;

                return (
                  <li key={rep.id} className="space-y-3 py-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-teal-700">
                          {isImage ? (
                            <FileImage className="h-5 w-5" />
                          ) : (
                            <FileText className="h-5 w-5" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-slate-900">
                            {rep.fileName}
                          </p>
                          <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            {rep.fileSize > 0 && (
                              <span>{formatBytes(rep.fileSize)}</span>
                            )}
                            <span>{rep.fileType}</span>
                            {renderStatusBadge(rep)}
                          </div>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {rep.status === "error" && (
                          <button
                            type="button"
                            onClick={() => onRetryUpload(rep)}
                            className="rounded-lg bg-rose-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                          >
                            Retry
                          </button>
                        )}
                        {isReady && (
                          <>
                            <button
                              type="button"
                              onClick={() => onAskInChat(rep.documentId!)}
                              className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-teal-700"
                            >
                              <MessageSquare className="h-3.5 w-3.5" />
                              Ask in Chat
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => onAnalyzeReport(rep.documentId!)}
                              className="inline-flex items-center gap-1 rounded-lg border border-teal-200 bg-teal-50 px-2.5 py-1.5 text-xs font-semibold text-teal-800 hover:bg-teal-100 disabled:opacity-50"
                            >
                              <Stethoscope className="h-3.5 w-3.5" />
                              {isBusy ? "Analyzing..." : "Analyze"}
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() =>
                                onExtractPrescription(rep.documentId!)
                              }
                              className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 disabled:opacity-50"
                            >
                              <Pill className="h-3.5 w-3.5" />
                              Read Rx
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          onClick={() => onRemoveReport(rep)}
                          className="shrink-0 rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          aria-label={`Remove ${rep.fileName}`}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* Stage 5A Structured Report Analysis Card */}
        {activeAnalysis && (
          <section className="space-y-4 rounded-2xl border border-teal-200 bg-white p-5 shadow-2xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-bold text-slate-900">
                Report Analysis Summary
              </h3>
              <div className="flex flex-wrap gap-2 text-xs font-semibold">
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700">
                  Within Range: {activeAnalysis.within_reference_range_count}
                </span>
                <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-800">
                  Outside Range: {activeAnalysis.outside_reference_range_count}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-700">
                  Uninterpretable: {activeAnalysis.uninterpretable_count}
                </span>
              </div>
            </div>
            <p className="text-sm text-slate-700">
              {activeAnalysis.report_overview}
            </p>

            <div className="space-y-3">
              {activeAnalysis.test_analyses.map((item, idx) => (
                <div
                  key={`${item.test_name}-${idx}`}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {item.test_name}:{" "}
                      <span className="text-teal-700">
                        {item.observed_value ?? "N/A"} {item.unit ?? ""}
                      </span>
                    </span>
                    <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-slate-700 border border-slate-200">
                      {item.range_assessment.replaceAll("_", " ")}
                    </span>
                  </div>
                  {item.reference_range && (
                    <p className="text-xs text-slate-500">
                      Reference range: {item.reference_range}
                    </p>
                  )}
                  <p className="text-xs leading-relaxed text-slate-700">
                    {item.explanation}
                  </p>
                  {item.sources.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {item.sources.map((s, sIdx) => (
                        <a
                          key={sIdx}
                          href={s.source_url || "#"}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 rounded bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-800 hover:bg-teal-100"
                        >
                          {s.title} ({s.license})
                          {s.source_url && <ExternalLink className="h-2.5 w-2.5" />}
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>

            {activeAnalysis.questions_for_healthcare_professional.length > 0 && (
              <div className="rounded-xl bg-teal-50/60 p-3 text-xs text-teal-950">
                <p className="font-semibold mb-1">
                  Questions for your healthcare professional:
                </p>
                <ul className="list-disc pl-4 space-y-0.5">
                  {activeAnalysis.questions_for_healthcare_professional.map(
                    (q, i) => (
                      <li key={i}>{q}</li>
                    )
                  )}
                </ul>
              </div>
            )}

            <p className="text-[11px] text-amber-800 bg-amber-50 rounded-lg p-2.5">
              {activeAnalysis.safety_disclaimer}
            </p>
          </section>
        )}

        {/* Stage 5B Structured Prescription Reader Card (never shown for laboratory reports) */}
        {activePrescription &&
          activePrescription.prescription.recognition_status !== "not_a_prescription" && (
          <section className="space-y-4 rounded-2xl border border-emerald-200 bg-white p-5 shadow-2xs">
            {/* Prescription Overview */}
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {language === "te" ? "ప్రిస్క్రిప్షన్ అవలోకనం" : "Prescription Overview"}
                </h3>
                <div className="mt-1.5 flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                    {language === "te" ? "రకం:" : "Type:"}{" "}
                    {activePrescription.prescription.document_type.replaceAll("_", " ")}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-semibold ${
                      activePrescription.prescription.recognition_status === "recognized"
                        ? "bg-emerald-50 text-emerald-700"
                        : activePrescription.prescription.recognition_status === "unreadable"
                          ? "bg-rose-50 text-rose-700"
                          : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    {language === "te" ? "స్థితి:" : "Status:"}{" "}
                    {activePrescription.prescription.recognition_status.replaceAll("_", " ")}
                  </span>
                  <span className="rounded-full bg-teal-50 px-2.5 py-0.5 font-semibold text-teal-800">
                    {language === "te" ? "గుర్తించిన మందులు:" : "Medicines identified:"}{" "}
                    {activePrescription.prescription.medicines.length}
                  </span>
                </div>
              </div>
              {activePrescription.prescription.requires_user_confirmation && (
                <button
                  type="button"
                  onClick={() =>
                    onExtractPrescription(
                      activePrescription.prescription.document_id,
                      true
                    )
                  }
                  className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
                >
                  {language === "te"
                    ? "ప్రిస్క్రిప్షన్‌గా నిర్ధారించండి"
                    : "Confirm & Extract as Prescription"}
                </button>
              )}
            </div>

            {/* Medicine Details */}
            {activePrescription.prescription.medicines.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {language === "te" ? "మందుల వివరాలు" : "Medicine Details"}
                </h4>
                {activePrescription.prescription.medicines.map((med, idx) => {
                  const matchedInfo = activePrescription.medicine_info.find(
                    (info) => {
                      const q = info.query.toLowerCase();
                      const orig = (info.original_extracted_name || "").toLowerCase();
                      const norm = (info.normalized_name || "").toLowerCase();
                      const medWritten = (med.medicine_name_as_written || "").toLowerCase();
                      const medNorm = (med.normalized_medicine_name || "").toLowerCase();
                      const medGeneric = (med.generic_name || "").toLowerCase();
                      return (
                        (orig && orig === medWritten) ||
                        q === medGeneric ||
                        q === medNorm ||
                        q === medWritten ||
                        (norm && (norm === medNorm || norm === medGeneric))
                      );
                    }
                  );

                  const verifyStatus =
                    matchedInfo?.verification_status ||
                    (matchedInfo?.found ? "verified" : "unable_to_identify");

                  return (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="text-sm font-bold text-slate-900">
                            {med.medicine_name_as_written ||
                              (language === "te" ? "అస్పష్టమైన మందు" : "Unreadable Medicine")}{" "}
                            {med.strength ? `(${med.strength})` : ""}
                          </p>
                          {med.generic_name && (
                            <p className="text-[11px] text-slate-500">
                              Generic: {med.generic_name}
                              {med.dosage_form ? ` · ${med.dosage_form}` : ""}
                            </p>
                          )}
                        </div>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            verifyStatus === "verified"
                              ? "bg-emerald-50 text-emerald-700"
                              : verifyStatus === "possible_match"
                                ? "bg-amber-50 text-amber-800"
                                : "bg-slate-200 text-slate-700"
                          }`}
                        >
                          {verifyStatus === "verified"
                            ? "Verified"
                            : verifyStatus === "possible_match"
                              ? "Possible match — confirmation needed"
                              : "Unable to identify"}
                        </span>
                      </div>

                      <div className="grid gap-1 sm:grid-cols-2 text-slate-700">
                        <p>
                          <strong>{language === "te" ? "మోతాదు:" : "Written Dose:"}</strong>{" "}
                          {med.prescribed_dose || "Not specified"}
                        </p>
                        <p>
                          <strong>{language === "te" ? "ఫ్రీక్వెన్సీ:" : "Frequency:"}</strong>{" "}
                          {med.frequency || "Not specified"}
                        </p>
                        <p>
                          <strong>{language === "te" ? "వ్యవధి:" : "Duration:"}</strong>{" "}
                          {med.duration || "Not specified"}
                        </p>
                        <p>
                          <strong>{language === "te" ? "సూచనలు:" : "Timing / Route:"}</strong>{" "}
                          {[med.timing_instructions, med.route].filter(Boolean).join(" · ") ||
                            "Not specified"}
                        </p>
                      </div>

                      {matchedInfo && verifyStatus === "verified" && matchedInfo.found && (
                        <div className="rounded-lg border border-teal-100 bg-white p-3 space-y-1.5">
                          <p className="font-semibold text-teal-900">
                            {matchedInfo.verified_brand_name || matchedInfo.verified_generic_name}
                            {matchedInfo.category ? ` · ${matchedInfo.category}` : ""}
                          </p>
                          {matchedInfo.verified_generic_name && (
                            <p className="text-slate-700">
                              <strong>Generic name:</strong> {matchedInfo.verified_generic_name}
                            </p>
                          )}
                          {matchedInfo.active_ingredients && matchedInfo.active_ingredients.length > 0 && (
                            <p className="text-slate-700">
                              <strong>Active ingredients:</strong> {matchedInfo.active_ingredients.join(" + ")}
                            </p>
                          )}
                          <p className="text-slate-700">
                            <strong>Uses:</strong> {matchedInfo.approved_uses || matchedInfo.localized_summary}
                          </p>
                          {matchedInfo.how_it_works && (
                            <p className="text-slate-600">
                              <strong>How it works:</strong> {matchedInfo.how_it_works}
                            </p>
                          )}
                          {matchedInfo.common_side_effects && (
                            <p className="text-slate-600">
                              <strong>Common side effects:</strong> {matchedInfo.common_side_effects}
                            </p>
                          )}
                          {matchedInfo.precautions && (
                            <p className="text-slate-600">
                              <strong>Precautions:</strong> {matchedInfo.precautions}
                            </p>
                          )}
                          {matchedInfo.source_name && (
                            <a
                              href={matchedInfo.source_url || "#"}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-[11px] font-medium text-teal-700 hover:underline"
                            >
                              Source: {matchedInfo.source_name}
                              {matchedInfo.source_url && <ExternalLink className="h-2.5 w-2.5" />}
                            </a>
                          )}
                        </div>
                      )}

                      {matchedInfo && verifyStatus === "possible_match" && (
                        <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 space-y-1.5 text-amber-950">
                          <p className="font-semibold">
                            Possible match — confirmation needed (unverified)
                          </p>
                          <p>{matchedInfo.localized_summary}</p>
                          {matchedInfo.candidate_matches && matchedInfo.candidate_matches.length > 0 && (
                            <ul className="list-disc pl-4 space-y-0.5 text-[11px]">
                              {matchedInfo.candidate_matches.map((cand, cIdx) => (
                                <li key={cIdx}>
                                  <strong>{cand.brand_name || cand.generic_name}</strong> ({cand.generic_name}) —{" "}
                                  {cand.reason}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}

                      {(!matchedInfo || verifyStatus === "unable_to_identify") && (
                        <div className="rounded-lg border border-slate-200 bg-white p-3 text-slate-700">
                          {matchedInfo?.localized_summary ||
                            "I could not confidently identify this medicine from the handwriting. Please verify the name with the prescribing doctor or pharmacist."}
                        </div>
                      )}

                      {med.verification_warnings.length > 0 && (
                        <p className="text-amber-800">
                          <strong>Verification:</strong> {med.verification_warnings.join(" ")}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {/* Instruction Explanations */}
            {activePrescription.instruction_explanations.length > 0 && (
              <div className="rounded-xl bg-teal-50/60 p-3 text-xs text-teal-950 space-y-1">
                <p className="font-semibold">
                  {language === "te" ? "సూచనల వివరణ:" : "Written Instruction Explanations:"}
                </p>
                <ul className="list-disc pl-4 space-y-0.5">
                  {activePrescription.instruction_explanations.map((exp, i) => (
                    <li key={i}>{exp}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Unclear Information */}
            {((activePrescription.prescription.unreadable_or_uncertain_sections?.length ?? 0) > 0 ||
              activePrescription.prescription.missing_or_unclear_fields.length > 0) && (
              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950 space-y-1">
                <p className="font-semibold">
                  {language === "te"
                    ? "అస్పష్టమైన సమాచారం (డాక్టర్/ఫార్మసిస్ట్‌తో నిర్ధారించండి):"
                    : "Unclear Information (Please verify with doctor or pharmacist):"}
                </p>
                <ul className="list-disc pl-4 space-y-0.5">
                  {(activePrescription.prescription.unreadable_or_uncertain_sections || []).map(
                    (item, i) => (
                      <li key={`u-${i}`}>{item}</li>
                    )
                  )}
                  {activePrescription.prescription.missing_or_unclear_fields.map((item, i) => (
                    <li key={`m-${i}`}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            <p className="text-[11px] text-amber-800 bg-amber-50 rounded-lg p-2.5">
              {activePrescription.prescription.extraction_disclaimer}
            </p>
          </section>
        )}
      </div>
    </div>
  );
}
