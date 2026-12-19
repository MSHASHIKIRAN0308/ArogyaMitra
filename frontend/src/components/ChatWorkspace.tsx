"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FileText,
  Info,
  Loader2,
  Mic,
  Paperclip,
  Pill,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  Stethoscope,
  X,
} from "lucide-react";
import { ArogyaLogo } from "@/components/ArogyaLogo";
import { UI_COPY } from "@/lib/i18n";
import {
  ChatMessage,
  Language,
  UploadedReportItem,
} from "@/types/chat";

interface ChatWorkspaceProps {
  messages: ChatMessage[];
  isLoading: boolean;
  errorMessage: string | null;
  language: Language;
  attachedDocument: UploadedReportItem | null;
  availableDocuments: UploadedReportItem[];
  onUploadFile: (file: File) => void;
  onAttachExistingDocument: (docId: string) => void;
  onDetachDocument: () => void;
  onRetryUpload: (item: UploadedReportItem) => void;
  onRunReportAnalysis: (documentId: string) => void;
  onRunPrescriptionExtraction: (documentId: string) => void;
  onSendMessage: (content: string) => void;
  onRetryLast: () => void;
  onDismissError: () => void;
}

const MAX_TEXTAREA_HEIGHT_PX = 144;
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

export function ChatWorkspace({
  messages,
  isLoading,
  errorMessage,
  language,
  attachedDocument,
  availableDocuments,
  onUploadFile,
  onAttachExistingDocument,
  onDetachDocument,
  onRetryUpload,
  onRunReportAnalysis,
  onRunPrescriptionExtraction,
  onSendMessage,
  onRetryLast,
  onDismissError,
}: ChatWorkspaceProps) {
  const copy = UI_COPY[language];
  const [input, setInput] = useState("");
  const [localFileError, setLocalFileError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [voiceNotice, setVoiceNotice] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const isUploading = attachedDocument?.status === "uploading";

  const adjustTextareaHeight = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX);
    el.style.height = `${nextHeight}px`;
    el.style.overflowY =
      el.scrollHeight > MAX_TEXTAREA_HEIGHT_PX ? "auto" : "hidden";
  };

  useEffect(() => {
    adjustTextareaHeight();
  }, [input]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (isLoading || isUploading) return;
    const trimmed = input.trim();
    if (!trimmed) return;
    onSendMessage(trimmed);
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.overflowY = "hidden";
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!isLoading && !isUploading) {
        handleSubmit(e);
      }
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setLocalFileError(null);
    const files = e.target.files;
    if (!files || files.length === 0) return;

    const file = files[0];
    const lowerName = file.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) =>
      lowerName.endsWith(ext)
    );
    const hasValidMime = [
      "application/pdf",
      "image/png",
      "image/jpeg",
    ].includes(file.type);

    if (!hasValidExt && !hasValidMime) {
      setLocalFileError(
        language === "te"
          ? "మద్దతు లేని ఫైల్ రకం. దయచేసి PDF, PNG, JPG లేదా JPEG ఫైల్‌ను ఎంచుకోండి."
          : "Unsupported file type. Please select a PDF, PNG, JPG, or JPEG file."
      );
      e.target.value = "";
      return;
    }

    if (file.size === 0) {
      setLocalFileError("Selected file is empty.");
      e.target.value = "";
      return;
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      setLocalFileError(
        language === "te"
          ? "ఫైల్ పరిమాణం 10 MB కంటే ఎక్కువగా ఉంది."
          : "File exceeds the 10 MB upload limit."
      );
      e.target.value = "";
      return;
    }

    onUploadFile(file);
    e.target.value = "";
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Clipboard may be unavailable
    }
  };

  const readyDocsToAttach = availableDocuments.filter(
    (d) =>
      d.documentId &&
      d.documentId !== attachedDocument?.documentId &&
      (d.status === "completed" || d.status === "extracted_text_only")
  );

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Scrollable Conversation Area */}
      <div className="flex-1 overflow-y-auto px-3 py-5 sm:px-6">
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 sm:gap-5">
          {messages.length === 0 ? (
            /* Empty / Welcome State */
            <div className="flex flex-col items-center py-4 text-center sm:py-10">
              <ArogyaLogo size={56} className="mb-4 rounded-2xl shadow-sm" />
              <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
                {copy.suggestedTitle}
              </h2>
              <div className="mt-4 w-full max-w-xl rounded-2xl border border-teal-100 bg-white p-4 text-left shadow-2xs sm:p-5">
                <p className="text-sm leading-relaxed text-slate-700 sm:text-base">
                  {copy.welcomeMessage}
                </p>
              </div>

              {/* Suggested Questions */}
              <div className="mt-5 grid w-full max-w-2xl gap-2.5 sm:mt-6 sm:grid-cols-2">
                {copy.suggestedQuestions.map((question) => (
                  <button
                    key={question}
                    type="button"
                    disabled={isLoading || isUploading}
                    onClick={() => onSendMessage(question)}
                    className="flex items-start gap-2.5 rounded-2xl border border-slate-200/90 bg-white p-3.5 text-left text-sm font-medium text-slate-700 shadow-2xs transition hover:border-teal-300 hover:bg-teal-50/40 hover:text-teal-900 disabled:opacity-50"
                  >
                    <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" />
                    <span className="break-words">{question}</span>
                  </button>
                ))}
              </div>

              {/* Safety Disclaimer */}
              <div className="mt-5 flex w-full max-w-xl items-start gap-2 rounded-xl border border-amber-200/60 bg-amber-50/80 px-4 py-3 text-left text-xs text-amber-900 sm:mt-6">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <span>{copy.disclaimer}</span>
              </div>
            </div>
          ) : (
            /* Message Thread */
            messages.map((msg) => {
              const isUser = msg.role === "user";
              const isNotice = msg.role === "system-notice";

              return (
                <div
                  key={msg.id}
                  className={`flex w-full ${
                    isUser ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[90%] rounded-2xl px-4 py-3 shadow-2xs sm:max-w-[78%] ${
                      isUser
                        ? "bg-teal-600 text-white"
                        : isNotice
                          ? "border border-amber-200 bg-amber-50/80 text-amber-950"
                          : "border border-slate-200 bg-white text-slate-800"
                    }`}
                  >
                    {isNotice && (
                      <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-amber-800">
                        <Info className="h-3.5 w-3.5 shrink-0" />
                        <span>Document Notice</span>
                      </div>
                    )}

                    {/* Attachments */}
                    {msg.attachments && msg.attachments.length > 0 && (
                      <div className="mb-2 flex flex-wrap gap-1.5">
                        {msg.attachments.map((att) => (
                          <span
                            key={att.id}
                            className={`inline-flex max-w-full items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium ${
                              isUser
                                ? "bg-teal-700/70 text-white"
                                : "bg-slate-100 text-slate-700"
                            }`}
                          >
                            <FileText className="h-3.5 w-3.5 shrink-0" />
                            <span className="max-w-[160px] truncate">
                              {att.name}
                            </span>
                          </span>
                        ))}
                      </div>
                    )}

                    <p className="whitespace-pre-wrap break-words text-sm leading-relaxed sm:text-[15px]">
                      {msg.content}
                    </p>

                    {/* Report Page References */}
                    {msg.reportPagesReferenced &&
                      msg.reportPagesReferenced.length > 0 && (
                        <p className="mt-2 text-[11px] font-medium text-teal-700">
                          Report pages referenced:{" "}
                          {msg.reportPagesReferenced.join(", ")}
                        </p>
                      )}

                    {/* RAG Citations */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-2.5 border-t border-slate-100 pt-2">
                        <p className="mb-1.5 flex items-center gap-1 text-[11px] font-semibold text-slate-500">
                          <BookOpen className="h-3 w-3 text-teal-600" />
                          <span>
                            {language === "te" ? "ఆధారాలు:" : "Sources:"}
                          </span>
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {msg.sources.map((src, idx) => (
                            <a
                              key={`${src.title}-${idx}`}
                              href={src.source_url || "#"}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex max-w-full items-center gap-1 rounded-lg border border-teal-100 bg-teal-50/70 px-2 py-1 text-[11px] font-medium text-teal-900 transition hover:bg-teal-100"
                            >
                              <span className="max-w-[180px] truncate">
                                {src.title}
                              </span>
                              <span className="text-teal-700">
                                ({src.license})
                              </span>
                              {src.source_url && (
                                <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                              )}
                            </a>
                          ))}
                        </div>
                      </div>
                    )}

                    <div
                      className={`mt-2 flex flex-wrap items-center justify-between gap-3 text-[11px] ${
                        isUser ? "text-teal-100" : "text-slate-400"
                      }`}
                    >
                      <span>{msg.timestamp}</span>
                      {!isUser && (
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleCopy(msg.id, msg.content)}
                            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                            aria-label={copy.copy}
                          >
                            {copiedId === msg.id ? (
                              <Check className="h-3 w-3 text-emerald-600" />
                            ) : (
                              <Copy className="h-3 w-3" />
                            )}
                            <span>
                              {copiedId === msg.id ? copy.copied : copy.copy}
                            </span>
                          </button>
                          <button
                            type="button"
                            onClick={onRetryLast}
                            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                            aria-label={copy.retry}
                          >
                            <RotateCcw className="h-3 w-3" />
                            <span>{copy.retry}</span>
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}

          {/* Loading Indicator */}
          {isLoading && (
            <div className="flex justify-start">
              <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-2xs">
                <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500 [animation-delay:-0.2s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500 [animation-delay:-0.1s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500" />
                <span className="ml-1 text-xs font-medium text-slate-500">
                  {copy.processing}
                </span>
              </div>
            </div>
          )}

          {/* Error State */}
          {(errorMessage || localFileError) && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <div className="flex min-w-0 flex-1 items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                <span className="break-words">
                  {localFileError || errorMessage}
                </span>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {errorMessage && (
                  <button
                    type="button"
                    onClick={onRetryLast}
                    className="rounded-lg bg-rose-600 px-3 py-1 text-xs font-semibold text-white hover:bg-rose-700"
                  >
                    {copy.retry}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    setLocalFileError(null);
                    onDismissError();
                  }}
                  className="rounded-lg p-1 text-rose-600 hover:bg-rose-100"
                  aria-label="Dismiss error"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Bottom Input Area */}
      <div className="border-t border-slate-200/80 bg-white/95 px-3 py-2.5 backdrop-blur-sm sm:px-6 sm:py-4">
        <div className="mx-auto w-full max-w-3xl">
          {voiceNotice && (
            <div className="mb-2 flex items-center justify-between gap-2 rounded-xl bg-slate-100 px-3 py-2 text-xs text-slate-700">
              <span>{copy.voiceInputNotice}</span>
              <button
                type="button"
                onClick={() => setVoiceNotice(false)}
                className="shrink-0 text-slate-500 hover:text-slate-800"
                aria-label="Close voice notice"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {/* Active Attached Document Bar */}
          {attachedDocument && (
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-200 bg-teal-50/80 px-3 py-2 text-xs">
              <div className="flex min-w-0 items-center gap-2">
                {attachedDocument.status === "uploading" ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-teal-700" />
                ) : attachedDocument.status === "error" ||
                  attachedDocument.status === "failed" ||
                  attachedDocument.status === "ocr_unavailable" ? (
                  <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                )}
                <div className="min-w-0">
                  <p className="truncate font-semibold text-teal-950">
                    {attachedDocument.fileName}
                  </p>
                  <p className="text-[11px] text-teal-800">
                    {attachedDocument.status === "uploading"
                      ? "Uploading & extracting..."
                      : attachedDocument.status === "completed"
                        ? `Processed (${attachedDocument.record?.page_count || 1} page(s)) · Ready for questions`
                        : attachedDocument.status === "extracted_text_only"
                          ? "Text extracted · Ready for questions"
                          : attachedDocument.status === "ocr_unavailable"
                            ? "OCR unavailable on server (scanned PDF/image)"
                            : attachedDocument.errorMessage ||
                              "Upload or extraction failed"}
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                {attachedDocument.status === "error" && (
                  <button
                    type="button"
                    onClick={() => onRetryUpload(attachedDocument)}
                    className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-rose-700"
                  >
                    Retry Upload
                  </button>
                )}
                {attachedDocument.documentId &&
                  (attachedDocument.status === "completed" ||
                    attachedDocument.status === "extracted_text_only") && (
                    <>
                      <button
                        type="button"
                        disabled={isLoading}
                        onClick={() =>
                          onRunReportAnalysis(attachedDocument.documentId!)
                        }
                        className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-teal-800 border border-teal-200 hover:bg-teal-100 disabled:opacity-50"
                      >
                        <Stethoscope className="h-3 w-3" />
                        Analyze Report
                      </button>
                      <button
                        type="button"
                        disabled={isLoading}
                        onClick={() =>
                          onRunPrescriptionExtraction(
                            attachedDocument.documentId!
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-emerald-800 border border-emerald-200 hover:bg-emerald-100 disabled:opacity-50"
                      >
                        <Pill className="h-3 w-3" />
                        Read Prescription
                      </button>
                    </>
                  )}
                <button
                  type="button"
                  onClick={onDetachDocument}
                  className="rounded p-1 text-teal-700 hover:bg-teal-100"
                  aria-label="Detach document from chat"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* Quick-attach existing uploaded document if none attached to this chat */}
          {!attachedDocument && readyDocsToAttach.length > 0 && (
            <div className="mb-2 flex items-center gap-2 overflow-x-auto text-xs text-slate-600">
              <span className="shrink-0 font-medium">Attach report:</span>
              {readyDocsToAttach.slice(0, 3).map((doc) => (
                <button
                  key={doc.documentId}
                  type="button"
                  onClick={() => onAttachExistingDocument(doc.documentId!)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-teal-300 hover:bg-teal-50"
                >
                  <FileText className="h-3 w-3 text-teal-600" />
                  <span className="max-w-[140px] truncate">{doc.fileName}</span>
                </button>
              ))}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="flex items-end gap-1.5 rounded-2xl border border-slate-200 bg-slate-50/70 p-1.5 shadow-xs focus-within:border-teal-500 focus-within:bg-white focus-within:ring-2 focus-within:ring-teal-500/15 sm:gap-2 sm:p-2"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,image/png,image/jpeg,.jpg,.jpeg"
              onChange={handleFileChange}
              className="hidden"
            />
            <button
              type="button"
              disabled={isUploading}
              onClick={() => fileInputRef.current?.click()}
              title={copy.attachReport}
              aria-label={copy.attachReport}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-slate-500 transition hover:bg-slate-200/70 hover:text-teal-700 disabled:opacity-50"
            >
              {isUploading ? (
                <Loader2 className="h-5 w-5 animate-spin text-teal-600" />
              ) : (
                <Paperclip className="h-5 w-5" />
              )}
            </button>

            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                attachedDocument?.documentId
                  ? `Ask about ${attachedDocument.fileName}...`
                  : copy.inputPlaceholder
              }
              className="min-h-[40px] max-h-36 flex-1 resize-none bg-transparent py-2 text-sm leading-5 text-slate-900 placeholder:text-slate-400 focus:outline-none sm:text-[15px]"
            />

            <button
              type="button"
              onClick={() => setVoiceNotice((v) => !v)}
              title={copy.voiceInputTitle}
              aria-label={copy.voiceInputTitle}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-slate-500 transition hover:bg-slate-200/70 hover:text-teal-700"
            >
              <Mic className="h-5 w-5" />
            </button>

            <button
              type="submit"
              disabled={isLoading || isUploading || !input.trim()}
              aria-label={copy.send}
              className="flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-xl bg-teal-600 px-3 text-sm font-semibold text-white transition hover:bg-teal-700 disabled:cursor-not-allowed disabled:bg-slate-300 sm:px-3.5"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">{copy.send}</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
