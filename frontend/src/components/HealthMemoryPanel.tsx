"use client";

import React, { useEffect, useState } from "react";
import {
  BrainCircuit,
  CheckCircle2,
  Pencil,
  Plus,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  HealthMemoryItem,
  MemoryCategory,
  clearAllHealthMemories,
  createHealthMemory,
  deleteHealthMemory,
  fetchHealthMemories,
  updateHealthMemory,
  updateHealthMemoryConsent,
} from "@/lib/api";
import { Language } from "@/types/chat";

interface HealthMemoryPanelProps {
  accessToken?: string | null;
  language: Language;
}

const CATEGORY_LABELS: Record<MemoryCategory, { en: string; te: string }> = {
  condition: { en: "Condition", te: "ఆరోగ్య సమస్య" },
  allergy: { en: "Allergy", te: "అలెర్జీ" },
  medication: { en: "Medication", te: "మందు" },
  medical_history: { en: "Medical History", te: "వైద్య చరిత్ర" },
  preference: { en: "Preference", te: "ప్రాధాన్యత" },
  report_summary: { en: "Report Summary", te: "నివేదిక సారాంశం" },
  ongoing_concern: { en: "Ongoing Concern", te: "కొనసాగుతున్న సమస్య" },
  health_goal: { en: "Health Goal", te: "ఆరోగ్య లక్ష్యం" },
  general: { en: "General", te: "సాధారణం" },
};

export function HealthMemoryPanel({
  accessToken,
  language,
}: HealthMemoryPanelProps) {
  const isTe = language === "te";
  const [consentGiven, setConsentGiven] = useState(false);
  const [memories, setMemories] = useState<HealthMemoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const [category, setCategory] = useState<MemoryCategory>("condition");
  const [memoryKey, setMemoryKey] = useState("");
  const [memoryValue, setMemoryValue] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState("");

  useEffect(() => {
    if (!accessToken) {
      return;
    }
    let active = true;
    fetchHealthMemories(accessToken)
      .then((data) => {
        if (!active) return;
        setConsentGiven(data.settings.consent_given);
        setMemories(data.memories);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : isTe
              ? "హెల్త్ మెమరీని లోడ్ చేయలేకపోయాము."
              : "Unable to load saved health memory."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [accessToken, isTe]);

  const showNotice = (msg: string) => {
    setNotice(msg);
    setTimeout(() => setNotice((prev) => (prev === msg ? null : prev)), 2500);
  };

  const handleToggleConsent = async (next: boolean) => {
    if (!accessToken) return;
    const prev = consentGiven;
    setConsentGiven(next);
    setError(null);
    try {
      const updated = await updateHealthMemoryConsent(next, accessToken);
      setConsentGiven(updated.consent_given);
      showNotice(
        updated.consent_given
          ? isTe
            ? "ఆరోగ్య మెమరీ అనుమతి ప్రారంభించబడింది."
            : "Health memory consent enabled."
          : isTe
            ? "ఆరోగ్య మెమరీ అనుమతి నిలిపివేయబడింది."
            : "Health memory consent disabled."
      );
    } catch (err) {
      setConsentGiven(prev);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update memory consent."
      );
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !memoryKey.trim() || !memoryValue.trim()) return;
    setError(null);
    try {
      const created = await createHealthMemory(
        {
          category,
          memory_key: memoryKey.trim(),
          memory_value: memoryValue.trim(),
          confirmed_by_user: true,
        },
        accessToken
      );
      setMemories((prev) => [created, ...prev]);
      setMemoryKey("");
      setMemoryValue("");
      showNotice(isTe ? "మెమరీ సేవ్ చేయబడింది." : "Health memory saved.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to save memory."
      );
    }
  };

  const handleSaveEdit = async (id: string) => {
    if (!accessToken || !editingValue.trim()) return;
    setError(null);
    try {
      const updated = await updateHealthMemory(
        id,
        { memory_value: editingValue.trim(), confirmed_by_user: true },
        accessToken
      );
      setMemories((prev) => prev.map((m) => (m.id === id ? updated : m)));
      setEditingId(null);
      setEditingValue("");
      showNotice(isTe ? "మెమరీ అప్‌డేట్ చేయబడింది." : "Health memory updated.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to update memory."
      );
    }
  };

  const handleDelete = async (id: string) => {
    if (!accessToken) return;
    setError(null);
    try {
      await deleteHealthMemory(id, accessToken);
      setMemories((prev) => prev.filter((m) => m.id !== id));
      setConfirmDeleteId(null);
      showNotice(isTe ? "మెమరీ తొలగించబడింది." : "Health memory deleted.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to delete memory."
      );
    }
  };

  const handleClearAll = async () => {
    if (!accessToken) return;
    setError(null);
    try {
      await clearAllHealthMemories(accessToken);
      setMemories([]);
      setConfirmClearAll(false);
      showNotice(isTe ? "అన్ని మెమరీలు తొలగించబడ్డాయి." : "All saved health memories cleared.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to clear memories."
      );
    }
  };

  return (
    <section className="space-y-4 rounded-2xl border border-teal-200/80 bg-white p-4 shadow-2xs sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              {isTe ? "వ్యక్తిగత ఆరోగ్య మెమరీ" : "Personal Health Memory"}
            </h3>
            <p className="text-xs text-slate-500">
              {isTe
                ? "మీ అనుమతితో మాత్రమే ArogyaMitra మీ ఆరోగ్య వివరాలను గుర్తుంచుకుంటుంది."
                : "ArogyaMitra remembers only health facts you explicitly confirm and save."}
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700">
          <ShieldCheck className="h-3.5 w-3.5" />
          {isTe ? "ప్రైవేట్ & RLS సురక్షితం" : "Private & RLS Protected"}
        </span>
      </div>

      {!accessToken ? (
        <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
          {isTe
            ? "సురక్షిత ఆరోగ్య మెమరీని ఉపయోగించడానికి దయచేసి సైన్ ఇన్ చేయండి."
            : "Please sign in to securely manage and use Personal Health Memory across chats."}
        </p>
      ) : (
        <>
          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3">
            <span className="text-xs font-medium text-slate-800">
              {isTe
                ? "సంభాషణలలో వ్యక్తిగత ఆరోగ్య మెమరీని ఉపయోగించడానికి అనుమతి"
                : "Enable consent-based Personal Health Memory in conversations"}
            </span>
            <input
              type="checkbox"
              checked={consentGiven}
              onChange={(e) => void handleToggleConsent(e.target.checked)}
              className="h-4 w-4 accent-teal-600"
            />
          </label>

          {notice && (
            <p className="rounded-xl border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-800">
              {notice}
            </p>
          )}

          {error && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
              {error}
            </p>
          )}

          {consentGiven && (
            <form onSubmit={handleAdd} className="grid gap-2.5 sm:grid-cols-4">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as MemoryCategory)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-teal-500 focus:outline-none"
              >
                {(Object.keys(CATEGORY_LABELS) as MemoryCategory[]).map((cat) => (
                  <option key={cat} value={cat}>
                    {isTe ? CATEGORY_LABELS[cat].te : CATEGORY_LABELS[cat].en}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={memoryKey}
                onChange={(e) => setMemoryKey(e.target.value)}
                placeholder={isTe ? "శీర్షిక (ఉదా: మధుమేహం)" : "Label (e.g., Diabetes)"}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-teal-500 focus:outline-none"
              />
              <input
                type="text"
                value={memoryValue}
                onChange={(e) => setMemoryValue(e.target.value)}
                placeholder={isTe ? "వివరాలు..." : "Details to remember..."}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-teal-500 focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1 rounded-xl bg-teal-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-teal-700"
              >
                <Plus className="h-3.5 w-3.5" />
                {isTe ? "జోడించు" : "Save"}
              </button>
            </form>
          )}

          {loading ? (
            <p className="text-xs text-slate-500">
              {isTe ? "లోడ్ అవుతోంది..." : "Loading saved memories..."}
            </p>
          ) : memories.length === 0 ? (
            <p className="text-xs text-slate-500">
              {isTe
                ? "ఇంకా ఏ ఆరోగ్య మెమరీ సేవ్ చేయబడలేదు."
                : "No personal health memories saved yet."}
            </p>
          ) : (
            <div className="space-y-2">
              {memories.map((mem) => (
                <div
                  key={mem.id}
                  className="flex flex-wrap items-start justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs"
                >
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded-full bg-teal-100 px-2 py-0.5 text-[10px] font-semibold text-teal-800">
                        {isTe
                          ? CATEGORY_LABELS[mem.category].te
                          : CATEGORY_LABELS[mem.category].en}
                      </span>
                      <span className="font-semibold text-slate-900">
                        {mem.memory_key}
                      </span>
                      {mem.confirmed_by_user && (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      )}
                    </div>
                    {editingId === mem.id ? (
                      <div className="flex gap-2 pt-1">
                        <input
                          type="text"
                          value={editingValue}
                          onChange={(e) => setEditingValue(e.target.value)}
                          className="flex-1 rounded-lg border border-slate-300 px-2 py-1 text-xs"
                        />
                        <button
                          type="button"
                          onClick={() => void handleSaveEdit(mem.id)}
                          className="rounded-lg bg-teal-600 px-2.5 py-1 text-[11px] font-semibold text-white"
                        >
                          {isTe ? "సేవ్" : "Save"}
                        </button>
                      </div>
                    ) : (
                      <p className="text-slate-700">{mem.memory_value}</p>
                    )}
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(mem.id);
                        setEditingValue(mem.memory_value);
                      }}
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-200 hover:text-slate-800"
                      aria-label="Edit memory"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    {confirmDeleteId === mem.id ? (
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => void handleDelete(mem.id)}
                          className="rounded-lg bg-rose-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-rose-700"
                        >
                          {isTe ? "తొలగించు" : "Confirm"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-lg border border-slate-300 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                        >
                          {isTe ? "రద్దు" : "Cancel"}
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(mem.id)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-100 hover:text-rose-700"
                        aria-label="Delete memory"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {confirmClearAll ? (
                <div className="flex flex-wrap items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-900">
                  <span>
                    {isTe
                      ? "అన్ని సేవ్ చేసిన ఆరోగ్య మెమరీలను శాశ్వతంగా తొలగించాలా?"
                      : "Permanently delete all saved health memories?"}
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleClearAll()}
                    className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-rose-700"
                  >
                    {isTe ? "అవును, తొలగించు" : "Yes, clear all"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmClearAll(false)}
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                  >
                    {isTe ? "రద్దు" : "Cancel"}
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmClearAll(true)}
                  className="text-xs font-medium text-rose-700 hover:underline"
                >
                  {isTe ? "అన్ని మెమరీలను తొలగించు" : "Clear all saved health memory"}
                </button>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
