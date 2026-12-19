"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Menu, X } from "lucide-react";
import { ArogyaLogo } from "@/components/ArogyaLogo";
import { ChatWorkspace } from "@/components/ChatWorkspace";
import { HealthProfileView } from "@/components/HealthProfileView";
import { MedicalReportsView } from "@/components/MedicalReportsView";
import { SettingsView } from "@/components/SettingsView";
import { Sidebar } from "@/components/Sidebar";
import {
  analyzeDocument,
  askAboutDocument,
  deleteDocument,
  extractPrescription,
  fetchBackendHealth,
  fetchDocuments,
  fetchSavedConversations,
  fetchSavedMessages,
  HealthStatus,
  PrescriptionExtractionApiResponse,
  ReportAnalysisApiResponse,
  sendChatMessage,
  smartAnalyzeDocument,
  uploadMedicalDocument,
} from "@/lib/api";
import { UI_COPY } from "@/lib/i18n";
import { getSupabaseBrowserClient } from "@/lib/supabase";
import {
  ActiveSection,
  ChatAttachment,
  ChatMessage,
  Conversation,
  DocumentRecord,
  HealthProfileData,
  Language,
  RagSource,
  UploadedReportItem,
} from "@/types/chat";

function mapDocumentRecordToItem(doc: DocumentRecord): UploadedReportItem {
  return {
    id: doc.document_id,
    documentId: doc.document_id,
    fileName: doc.file_name,
    fileType: doc.file_type,
    fileSize: 0,
    uploadedAt: doc.created_at
      ? new Date(doc.created_at).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })
      : "",
    status: doc.processing_status,
    record: doc,
  };
}

function formatAnalysisForChat(res: ReportAnalysisApiResponse): {
  text: string;
  sources: RagSource[];
} {
  const lines: string[] = [res.report_overview, ""];
  lines.push(
    `Tests analyzed: ${res.total_tests} (Within range: ${res.within_reference_range_count}, Outside range: ${res.outside_reference_range_count}, Uninterpretable: ${res.uninterpretable_count})`
  );
  const allSources: RagSource[] = [];
  for (const t of res.test_analyses) {
    lines.push(
      `\n• ${t.test_name}: ${t.observed_value ?? "N/A"} ${t.unit ?? ""} (${t.range_assessment.replaceAll("_", " ")})`
    );
    if (t.reference_range) lines.push(`  Reference range: ${t.reference_range}`);
    lines.push(`  ${t.explanation}`);
    for (const s of t.sources) {
      if (!allSources.some((x) => x.title === s.title && x.source_url === s.source_url)) {
        allSources.push(s);
      }
    }
  }
  if (res.questions_for_healthcare_professional.length > 0) {
    lines.push("\nQuestions for your healthcare professional:");
    res.questions_for_healthcare_professional.forEach((q) => lines.push(`- ${q}`));
  }
  lines.push(`\n${res.safety_disclaimer}`);
  return { text: lines.join("\n"), sources: allSources };
}

function formatPrescriptionForChat(res: PrescriptionExtractionApiResponse): string {
  const rx = res.prescription;
  const lines: string[] = [
    `Prescription Overview: ${rx.document_type.replaceAll("_", " ")} | Status: ${rx.recognition_status.replaceAll("_", " ")} | Medicines identified: ${rx.medicines.length}`,
  ];
  if (rx.requires_user_confirmation) {
    lines.push(
      "Note: Please confirm in Medical Reports if this document is a prescription."
    );
  }
  if (rx.medicines.length > 0) {
    lines.push("\nExtracted Medicines:");
    for (const m of rx.medicines) {
      lines.push(
        `• ${m.medicine_name_as_written || "Unreadable"} ${m.strength || ""} (${m.extraction_confidence} confidence) — Dose: ${m.prescribed_dose || "N/A"}, Frequency: ${m.frequency || "N/A"}, Duration: ${m.duration || "N/A"}`
      );
    }
  }
  if ((rx.unreadable_or_uncertain_sections?.length ?? 0) > 0) {
    lines.push("\nUnclear / Unreadable Sections (verify with doctor or pharmacist):");
    rx.unreadable_or_uncertain_sections?.forEach((u) => lines.push(`- ${u}`));
  }
  if (res.instruction_explanations.length > 0) {
    lines.push("\nInstruction Explanations:");
    res.instruction_explanations.forEach((e) => lines.push(`- ${e}`));
  }
  if (rx.verification_warnings.length > 0) {
    lines.push("\nVerification Warnings:");
    rx.verification_warnings.forEach((w) => lines.push(`- ${w}`));
  }
  if (res.medicine_info.length > 0) {
    lines.push("\nVerified Medicine Information:");
    for (const info of res.medicine_info) {
      lines.push(
        `• ${info.verified_generic_name || info.query}${info.source_name ? ` (${info.source_name})` : ""}: ${info.localized_summary}`
      );
    }
  }
  lines.push(`\n${rx.extraction_disclaimer}`);
  return lines.join("\n");
}

export default function Home() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<ActiveSection>("chat");
  const [language, setLanguage] = useState<Language>("en");

  // Supabase Auth state
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [authUserId, setAuthUserId] = useState<string | null>(null);
  const [authEmail, setAuthEmail] = useState<string | null>(null);
  const authUserIdRef = useRef<string | null>(null);
  const loadedForUserRef = useRef<string | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"signin" | "signup">("signin");
  const [authFormEmail, setAuthFormEmail] = useState("");
  const [authFormPassword, setAuthFormPassword] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authMessage, setAuthMessage] = useState<string | null>(null);

  // Conversations state
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);
  const [draftDocumentId, setDraftDocumentId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Health profile state (UI-only until Stage 5C+)
  const [profile, setProfile] = useState<HealthProfileData>({
    fullName: "",
    ageGroup: "",
    bloodGroup: "",
    conditions: [],
    allergies: [],
    medications: [],
    consentGiven: false,
  });

  // Uploaded documents state (real backend Stage 4G/5A/5B)
  const [reports, setReports] = useState<UploadedReportItem[]>([]);
  const [activeAnalysis, setActiveAnalysis] =
    useState<ReportAnalysisApiResponse | null>(null);
  const [activePrescription, setActivePrescription] =
    useState<PrescriptionExtractionApiResponse | null>(null);
  const [analyzingDocId, setAnalyzingDocId] = useState<string | null>(null);

  // Live backend health status
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const copy = UI_COPY[language];

  const checkHealth = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const data = await fetchBackendHealth();
      setHealth(data);
    } catch (err) {
      setHealthError(
        err instanceof Error ? err.message : "Backend API unreachable"
      );
      setHealth(null);
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchBackendHealth()
      .then((data) => {
        if (!cancelled) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setHealthError(
            err instanceof Error ? err.message : "Backend API unreachable"
          );
          setHealth(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setHealthLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Subscribe to Supabase Auth session changes (single listener, safe on TOKEN_REFRESHED)
  useEffect(() => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) return;

    supabase.auth.getSession().then(({ data }) => {
      const session = data.session;
      const uid = session?.user?.id ?? null;
      authUserIdRef.current = uid;
      setAuthUserId(uid);
      setAccessToken(session?.access_token ?? null);
      setAuthEmail(session?.user?.email ?? null);
    });

    const { data: listener } = supabase.auth.onAuthStateChange(
      (event, session) => {
        const nextUid = session?.user?.id ?? null;
        const prevUid = authUserIdRef.current;

        // Always update token silently so API calls stay authenticated
        setAccessToken(session?.access_token ?? null);
        setAuthEmail(session?.user?.email ?? null);

        if (event === "TOKEN_REFRESHED") {
          // CRITICAL: Never wipe conversations or active chat messages on token refresh
          return;
        }

        if (event === "SIGNED_OUT" || (prevUid && !nextUid)) {
          if (prevUid) {
            try {
              sessionStorage.removeItem(`arogyamitra_active_conv_${prevUid}`);
            } catch {
              // ignore storage errors
            }
          }
          authUserIdRef.current = null;
          loadedForUserRef.current = null;
          setAuthUserId(null);
          if (prevUid) {
            setErrorMessage(
              "Your session has ended. Please sign in again to continue your saved conversations."
            );
          }
          return;
        }

        if (nextUid && nextUid !== prevUid) {
          authUserIdRef.current = nextUid;
          setAuthUserId(nextUid);
        }
      }
    );

    return () => {
      listener.subscription.unsubscribe();
    };
  }, []);

  // Persist active conversation ID per user in sessionStorage for safe refresh restoration
  useEffect(() => {
    if (!authUserId || !activeConversationId || activeConversationId.startsWith("local-")) {
      return;
    }
    try {
      sessionStorage.setItem(
        `arogyamitra_active_conv_${authUserId}`,
        activeConversationId
      );
    } catch {
      // ignore storage errors
    }
  }, [authUserId, activeConversationId]);

  // Load saved conversations and uploaded documents ONCE per authenticated user (merge, never wipe!)
  useEffect(() => {
    if (!accessToken || !authUserId) return;
    if (loadedForUserRef.current === authUserId) return;
    loadedForUserRef.current = authUserId;
    let cancelled = false;

    fetchSavedConversations(accessToken)
      .then((saved) => {
        if (cancelled) return;
        setConversations((prev) => {
          const prevById = new Map(prev.map((c) => [c.id, c]));
          const merged = saved.map((c) => {
            const existing = prevById.get(c.id);
            if (existing) {
              return {
                ...existing,
                title: c.title,
                language: c.language,
                updatedAt: new Date(c.updated_at).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                }),
              };
            }
            return {
              id: c.id,
              title: c.title,
              language: c.language,
              updatedAt: new Date(c.updated_at).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              }),
              messages: [],
            };
          });
          // Preserve any unsaved local conversation currently in progress
          const unsavedLocal = prev.filter(
            (c) => c.id.startsWith("local-") && c.messages.length > 0
          );
          return [...unsavedLocal, ...merged];
        });

        // Restore previously active conversation after page refresh
        let restoredId: string | null = null;
        try {
          restoredId = sessionStorage.getItem(
            `arogyamitra_active_conv_${authUserId}`
          );
        } catch {
          restoredId = null;
        }
        if (restoredId && saved.some((c) => c.id === restoredId)) {
          setActiveConversationId((curr) => curr ?? restoredId);
          fetchSavedMessages(restoredId, accessToken)
            .then((rows) => {
              if (cancelled) return;
              const mapped: ChatMessage[] = rows.map((row, idx) => ({
                id: `saved-${restoredId}-${idx}`,
                role: row.role,
                content: row.content,
                sources: row.sources,
                timestamp: "",
              }));
              setConversations((prev) =>
                prev.map((c) =>
                  c.id === restoredId && c.messages.length === 0
                    ? { ...c, messages: mapped }
                    : c
                )
              );
            })
            .catch(() => {
              // Keep existing state on transient error
            });
        }
      })
      .catch(() => {
        // Keep current state on transient API failure; allow retry on next mount
        loadedForUserRef.current = null;
      });

    fetchDocuments(accessToken)
      .then((docs) => {
        if (cancelled) return;
        setReports(docs.map(mapDocumentRecordToItem));
      })
      .catch(() => {
        // Keep current state
      });

    return () => {
      cancelled = true;
    };
  }, [accessToken, authUserId]);

  const activeConversation =
    conversations.find((c) => c.id === activeConversationId) || null;
  const activeMessages = activeConversation?.messages ?? [];

  const effectiveDocumentId = activeConversation
    ? activeConversation.attachedDocumentId ?? null
    : draftDocumentId;

  const attachedDocument =
    reports.find(
      (r) => r.documentId === effectiveDocumentId || r.id === effectiveDocumentId
    ) || null;

  const setActiveDocForCurrentChat = (docOrTempId: string | null) => {
    if (activeConversationId) {
      setConversations((prev) =>
        prev.map((c) =>
          c.id === activeConversationId
            ? { ...c, attachedDocumentId: docOrTempId }
            : c
        )
      );
    } else {
      setDraftDocumentId(docOrTempId);
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setDraftDocumentId(null);
    setErrorMessage(null);
  };

  const handleSelectConversation = async (id: string) => {
    setActiveConversationId(id);
    setErrorMessage(null);

    const existing = conversations.find((c) => c.id === id);
    if (accessToken && existing && existing.messages.length === 0) {
      try {
        const rows = await fetchSavedMessages(id, accessToken);
        const mapped: ChatMessage[] = rows.map((row, idx) => ({
          id: `saved-${id}-${idx}`,
          role: row.role,
          content: row.content,
          sources: row.sources,
          timestamp: "",
        }));
        setConversations((prev) =>
          prev.map((c) => (c.id === id ? { ...c, messages: mapped } : c))
        );
      } catch {
        // Ignore if unable to load saved history
      }
    }
  };

  const handleDeleteConversation = (id: string) => {
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeConversationId === id) {
      setActiveConversationId(null);
    }
  };

  const handleUploadFile = async (file: File, existingTempId?: string) => {
    if (!accessToken) {
      setAuthError(
        "Please sign in to upload and analyze medical documents securely."
      );
      setAuthModalOpen(true);
      return;
    }

    const tempId = existingTempId || `uploading-${Date.now()}-${file.name}`;
    const pendingItem: UploadedReportItem = {
      id: tempId,
      fileName: file.name,
      fileType: file.type || "application/octet-stream",
      fileSize: file.size,
      uploadedAt: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
      status: "uploading",
      rawFile: file,
    };

    setReports((prev) => {
      const exists = prev.some((r) => r.id === tempId);
      if (exists) {
        return prev.map((r) => (r.id === tempId ? pendingItem : r));
      }
      return [pendingItem, ...prev];
    });
    setActiveDocForCurrentChat(tempId);
    setErrorMessage(null);

    try {
      const uploaded = await uploadMedicalDocument(
        file,
        accessToken,
        activeConversationId
      );
      const completedItem = mapDocumentRecordToItem(uploaded);
      completedItem.fileSize = file.size;

      setReports((prev) =>
        prev.map((r) => (r.id === tempId ? completedItem : r))
      );

      // Update conversation attachment from tempId -> real document_id
      setConversations((prev) =>
        prev.map((c) =>
          c.attachedDocumentId === tempId
            ? { ...c, attachedDocumentId: uploaded.document_id }
            : c
        )
      );
      setDraftDocumentId((prev) =>
        prev === tempId ? uploaded.document_id : prev
      );
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Document upload failed.";
      setReports((prev) =>
        prev.map((r) =>
          r.id === tempId ? { ...r, status: "error", errorMessage: msg } : r
        )
      );
      setErrorMessage(msg);
    }
  };

  const handleRetryUpload = (item: UploadedReportItem) => {
    if (item.rawFile) {
      void handleUploadFile(item.rawFile, item.id);
    }
  };

  const handleRemoveReport = async (item: UploadedReportItem) => {
    if (item.documentId && accessToken) {
      try {
        await deleteDocument(item.documentId, accessToken);
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : "Unable to delete document."
        );
        return;
      }
    }
    setReports((prev) => prev.filter((r) => r.id !== item.id));
    if (effectiveDocumentId === item.documentId || effectiveDocumentId === item.id) {
      setActiveDocForCurrentChat(null);
    }
    if (activeAnalysis?.document_id === item.documentId) {
      setActiveAnalysis(null);
    }
    if (activePrescription?.prescription.document_id === item.documentId) {
      setActivePrescription(null);
    }
  };

  const appendAssistantMessageToConv = (
    localConvId: string,
    msg: ChatMessage,
    persistedConvId?: string
  ) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id === localConvId
          ? {
              ...c,
              id: persistedConvId || c.id,
              messages: [...c.messages, msg],
            }
          : c
      )
    );
    if (persistedConvId) {
      setActiveConversationId(persistedConvId);
    }
  };

  const dispatchChatRequest = async (
    content: string,
    convId: string | null,
    priorMessages: ChatMessage[],
    localConvId: string,
    docForChat: UploadedReportItem | null
  ) => {
    setIsLoading(true);
    setErrorMessage(null);

    try {
      // 1. Document-attached workflow
      if (docForChat) {
        if (docForChat.status === "uploading") {
          appendAssistantMessageToConv(localConvId, {
            id: `notice-${Date.now()}`,
            role: "system-notice",
            content:
              "Your document is still uploading and extracting. Please wait a moment and try again.",
            timestamp: new Date().toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          });
          return;
        }
        if (docForChat.status === "error") {
          setErrorMessage(
            docForChat.errorMessage ||
              "Document upload failed. Please retry the upload before asking questions."
          );
          return;
        }
        if (
          docForChat.status === "ocr_unavailable" ||
          docForChat.status === "failed"
        ) {
          appendAssistantMessageToConv(localConvId, {
            id: `notice-${Date.now()}`,
            role: "system-notice",
            content:
              "This document was uploaded, but readable text could not be extracted (scanned PDFs/images require OCR on the server). Please upload a text-based PDF or retry.",
            timestamp: new Date().toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          });
          return;
        }
        if (docForChat.documentId && accessToken) {
          const lower = content.toLowerCase();
          const isExplicitRxExtract =
            /^(read|extract|scan)\s+(my\s+)?(uploaded\s+)?prescription$/i.test(
              lower.trim()
            );
          const isExplicitAnalyze =
            /^(analyze|summarize)\s+(my\s+)?(uploaded\s+)?(medical\s+)?report$/i.test(
              lower.trim()
            );

          if (isExplicitRxExtract) {
            const rxRes = await extractPrescription(
              docForChat.documentId,
              language,
              accessToken,
              true
            );
            setActivePrescription(rxRes);
            appendAssistantMessageToConv(localConvId, {
              id: `assistant-${Date.now()}`,
              role: "assistant",
              content: formatPrescriptionForChat(rxRes),
              timestamp: new Date().toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              }),
            });
            return;
          }

          if (isExplicitAnalyze) {
            const analysisRes = await analyzeDocument(
              docForChat.documentId,
              language,
              accessToken
            );
            setActiveAnalysis(analysisRes);
            const formatted = formatAnalysisForChat(analysisRes);
            appendAssistantMessageToConv(localConvId, {
              id: `assistant-${Date.now()}`,
              role: "assistant",
              content: formatted.text,
              sources: formatted.sources,
              timestamp: new Date().toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              }),
            });
            return;
          }

          const docHistoryPayload = priorMessages
            .filter((m) => m.role === "user" || m.role === "assistant")
            .slice(-8)
            .map((m) => ({
              role: m.role as "user" | "assistant",
              content: m.content,
            }));

          const askRes = await askAboutDocument(
            docForChat.documentId,
            content,
            "auto",
            accessToken,
            docHistoryPayload
          );
          appendAssistantMessageToConv(localConvId, {
            id: `assistant-${Date.now()}`,
            role: "assistant",
            content: askRes.answer,
            sources: askRes.sources,
            reportPagesReferenced: askRes.report_pages_referenced,
            timestamp: new Date().toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          });
          return;
        }
      }

      // 2. Standard RAG Chat workflow
      const historyPayload = accessToken
        ? undefined
        : priorMessages
            .filter((m) => m.role === "user" || m.role === "assistant")
            .slice(-20)
            .map((m) => ({
              role: m.role as "user" | "assistant",
              content: m.content,
            }));

      const result = await sendChatMessage({
        message: content,
        conversation_id: convId,
        language: "auto",
        history: historyPayload,
        accessToken,
      });

      appendAssistantMessageToConv(
        localConvId,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: result.response,
          sources: result.sources,
          timestamp: new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          }),
        },
        result.persisted ? result.conversation_id : undefined
      );

      // Case F: Document uploaded in Medical Reports but not attached to this chat
      const hasReadyDocs = reports.some(
        (r) =>
          r.documentId &&
          (r.status === "completed" || r.status === "extracted_text_only")
      );
      if (
        !docForChat &&
        hasReadyDocs &&
        /\b(report|prescription|blood test|uploaded|lab|document)\b/i.test(
          content
        )
      ) {
        appendAssistantMessageToConv(localConvId, {
          id: `notice-${Date.now() + 1}`,
          role: "system-notice",
          content:
            "You have uploaded document(s) in Medical Reports that are not attached to this conversation yet. Click an uploaded report chip right above the message box to attach it.",
          timestamp: new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          }),
        });
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to get a response from ArogyaMitra."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendMessage = async (content: string) => {
    if (isLoading) return;
    const now = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });

    const attChip: ChatAttachment[] | undefined = attachedDocument
      ? [
          {
            id: attachedDocument.id,
            name: attachedDocument.fileName,
            size: attachedDocument.fileSize,
            type: attachedDocument.fileType,
            documentId: attachedDocument.documentId,
            uploadStatus: attachedDocument.status,
          },
        ]
      : undefined;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content,
      timestamp: now,
      attachments: attChip,
    };

    const existingConv = conversations.find(
      (c) => c.id === activeConversationId
    );
    const priorMessages = existingConv?.messages ?? [];
    const backendConvId =
      accessToken && existingConv && !existingConv.id.startsWith("local-")
        ? existingConv.id
        : null;

    let localTargetId = activeConversationId;
    if (!localTargetId || !existingConv) {
      localTargetId = `local-${Date.now()}`;
      const title =
        content.length > 36 ? `${content.slice(0, 36).trim()}...` : content;
      const newConv: Conversation = {
        id: localTargetId,
        title,
        language,
        updatedAt: now,
        messages: [userMsg],
        attachedDocumentId: draftDocumentId,
      };
      setConversations((prev) => [newConv, ...prev]);
      setActiveConversationId(localTargetId);
      setDraftDocumentId(null);
    } else {
      setConversations((prev) =>
        prev.map((c) =>
          c.id === localTargetId
            ? { ...c, updatedAt: now, messages: [...c.messages, userMsg] }
            : c
        )
      );
    }

    await dispatchChatRequest(
      content,
      backendConvId,
      priorMessages,
      localTargetId,
      attachedDocument
    );
  };

  const handleRetryLast = async () => {
    if (isLoading || !activeConversation) return;
    const lastUserIndex = [...activeConversation.messages]
      .reverse()
      .findIndex((m) => m.role === "user");
    if (lastUserIndex === -1) return;

    const actualIndex = activeConversation.messages.length - 1 - lastUserIndex;
    const lastUserMsg = activeConversation.messages[actualIndex];
    const priorMessages = activeConversation.messages.slice(0, actualIndex);
    const backendConvId =
      accessToken && !activeConversation.id.startsWith("local-")
        ? activeConversation.id
        : null;

    await dispatchChatRequest(
      lastUserMsg.content,
      backendConvId,
      priorMessages,
      activeConversation.id,
      attachedDocument
    );
  };

  const handleAnalyzeFromView = async (documentId: string) => {
    if (!accessToken) return;
    setAnalyzingDocId(documentId);
    setErrorMessage(null);
    // Clear both panels first so stale prescription or lab cards never linger across documents/types
    setActiveAnalysis(null);
    setActivePrescription(null);
    try {
      const res = await smartAnalyzeDocument(documentId, language, accessToken);
      if (res.workflow === "prescription" && res.prescription) {
        setActivePrescription(res.prescription);
      } else if (res.analysis) {
        setActiveAnalysis(res.analysis);
      } else if (res.workflow === "needs_clarification") {
        setErrorMessage(res.message);
      } else {
        setErrorMessage(res.message || "Unable to route this document automatically.");
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Document analysis failed."
      );
    } finally {
      setAnalyzingDocId(null);
    }
  };

  const handleExtractPrescriptionFromView = async (
    documentId: string,
    confirmAsRx = false
  ) => {
    if (!accessToken) return;
    setAnalyzingDocId(documentId);
    setErrorMessage(null);
    setActiveAnalysis(null);
    try {
      const res = await extractPrescription(
        documentId,
        language,
        accessToken,
        confirmAsRx
      );
      if (res.prescription.recognition_status === "not_a_prescription" && !confirmAsRx) {
        setActivePrescription(null);
        // Automatically route laboratory reports to Stage 5A Report Analyzer
        const smart = await smartAnalyzeDocument(documentId, language, accessToken);
        if (smart.analysis) {
          setActiveAnalysis(smart.analysis);
          return;
        }
      }
      setActivePrescription(res);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Prescription extraction failed."
      );
    } finally {
      setAnalyzingDocId(null);
    }
  };

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setAuthError("Supabase is not configured in frontend/.env.local.");
      return;
    }
    setAuthLoading(true);
    setAuthError(null);
    setAuthMessage(null);

    try {
      if (authMode === "signin") {
        const { error } = await supabase.auth.signInWithPassword({
          email: authFormEmail.trim(),
          password: authFormPassword,
        });
        if (error) throw error;
        setAuthModalOpen(false);
        setAuthFormPassword("");
      } else {
        const { data, error } = await supabase.auth.signUp({
          email: authFormEmail.trim(),
          password: authFormPassword,
        });
        if (error) throw error;
        if (data.session) {
          setAuthModalOpen(false);
          setAuthFormPassword("");
        } else {
          setAuthMessage(
            "Account created. Please check your email to confirm, or sign in."
          );
        }
      }
    } catch (err) {
      setAuthError(
        err instanceof Error ? err.message : "Authentication failed."
      );
    } finally {
      setAuthLoading(false);
    }
  };

  const handleSignOut = async () => {
    const supabase = getSupabaseBrowserClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    setConversations([]);
    setReports([]);
    setActiveConversationId(null);
    setDraftDocumentId(null);
    setActiveAnalysis(null);
    setActivePrescription(null);
  };

  const isBackendConnected =
    !healthError && health?.database_status === "connected";

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[#F7FAF9] text-slate-900">
      {/* Sidebar */}
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        activeSection={activeSection}
        onSelectSection={setActiveSection}
        conversations={conversations}
        activeConversationId={activeConversationId}
        onSelectConversation={(id) => void handleSelectConversation(id)}
        onNewChat={handleNewChat}
        onDeleteConversation={handleDeleteConversation}
        language={language}
        userName={profile.fullName}
        authEmail={authEmail}
        onOpenAuth={() => {
          setAuthError(null);
          setAuthMessage(null);
          setAuthModalOpen(true);
        }}
        onSignOut={() => void handleSignOut()}
      />

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200/80 bg-white/90 px-3 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 lg:hidden">
              <ArogyaLogo size={28} />
              <span className="font-bold text-slate-900">ArogyaMitra</span>
            </div>
            <h1 className="hidden truncate text-sm font-semibold text-slate-700 lg:block">
              {activeSection === "chat"
                ? activeConversation?.title || copy.navChat
                : activeSection === "profile"
                  ? copy.navProfile
                  : activeSection === "reports"
                    ? copy.navReports
                    : copy.navSettings}
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {/* Backend Status Pill */}
            <button
              type="button"
              onClick={() => setActiveSection("settings")}
              className="hidden items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 sm:inline-flex"
              title={copy.settings.connectivitySection}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  healthLoading
                    ? "animate-pulse bg-slate-400"
                    : isBackendConnected
                      ? "bg-emerald-500"
                      : "bg-amber-500"
                }`}
              />
              <span>
                {healthLoading
                  ? copy.settings.checking
                  : isBackendConnected
                    ? copy.apiDbConnected
                    : copy.checkStatus}
              </span>
            </button>
          </div>
        </header>

        {/* Active Workspace */}
        {activeSection === "chat" && (
          <ChatWorkspace
            messages={activeMessages}
            isLoading={isLoading}
            errorMessage={errorMessage}
            language={language}
            attachedDocument={attachedDocument}
            availableDocuments={reports}
            onUploadFile={(file) => void handleUploadFile(file)}
            onAttachExistingDocument={(docId) =>
              setActiveDocForCurrentChat(docId)
            }
            onDetachDocument={() => setActiveDocForCurrentChat(null)}
            onRetryUpload={handleRetryUpload}
            onRunReportAnalysis={() =>
              void handleSendMessage("Analyze my uploaded medical report")
            }
            onRunPrescriptionExtraction={() =>
              void handleSendMessage("Read my uploaded prescription")
            }
            onSendMessage={(c) => void handleSendMessage(c)}
            onRetryLast={() => void handleRetryLast()}
            onDismissError={() => setErrorMessage(null)}
          />
        )}

        {activeSection === "profile" && (
          <HealthProfileView
            profile={profile}
            language={language}
            accessToken={accessToken}
            onUpdateProfile={setProfile}
          />
        )}

        {activeSection === "reports" && (
          <MedicalReportsView
            reports={reports}
            language={language}
            isAuthenticated={!!accessToken}
            activeAnalysis={activeAnalysis}
            activePrescription={activePrescription}
            analyzingDocId={analyzingDocId}
            onRequireSignIn={() => {
              setAuthError("Please sign in to upload and analyze documents.");
              setAuthModalOpen(true);
            }}
            onUploadFile={(file) => void handleUploadFile(file)}
            onRetryUpload={handleRetryUpload}
            onRemoveReport={(item) => void handleRemoveReport(item)}
            onAskInChat={(docId) => {
              setActiveDocForCurrentChat(docId);
              setActiveSection("chat");
            }}
            onAnalyzeReport={(docId) => void handleAnalyzeFromView(docId)}
            onExtractPrescription={(docId, confirm) =>
              void handleExtractPrescriptionFromView(docId, confirm)
            }
          />
        )}

        {activeSection === "settings" && (
          <SettingsView
            language={language}
            onChangeLanguage={setLanguage}
            health={health}
            healthLoading={healthLoading}
            healthError={healthError}
            onRefreshHealth={checkHealth}
          />
        )}
      </div>

      {/* Supabase Auth Modal */}
      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">
                {authMode === "signin" ? "Sign In" : "Create Account"}
              </h2>
              <button
                type="button"
                onClick={() => setAuthModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Close sign in dialog"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Sign in with Supabase to save conversations and upload medical
              reports securely.
            </p>

            <form onSubmit={handleAuthSubmit} className="mt-4 space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Email
                </label>
                <input
                  type="email"
                  required
                  value={authFormEmail}
                  onChange={(e) => setAuthFormEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Password
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={authFormPassword}
                  onChange={(e) => setAuthFormPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
              </div>

              {authError && (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {authError}
                </p>
              )}
              {authMessage && (
                <p className="rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                  {authMessage}
                </p>
              )}

              <button
                type="submit"
                disabled={authLoading}
                className="w-full rounded-xl bg-teal-600 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-700 disabled:opacity-50"
              >
                {authLoading
                  ? "Please wait..."
                  : authMode === "signin"
                    ? "Sign In"
                    : "Sign Up"}
              </button>
            </form>

            <div className="mt-4 text-center text-xs text-slate-500">
              {authMode === "signin" ? (
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("signup");
                    setAuthError(null);
                  }}
                  className="font-medium text-teal-700 hover:underline"
                >
                  Need an account? Sign up
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("signin");
                    setAuthError(null);
                  }}
                  className="font-medium text-teal-700 hover:underline"
                >
                  Already have an account? Sign in
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
