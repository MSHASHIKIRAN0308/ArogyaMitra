"use client";

import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Globe,
  RefreshCw,
  Server,
  Settings,
  ShieldCheck,
} from "lucide-react";
import { HealthStatus } from "@/lib/api";
import { UI_COPY } from "@/lib/i18n";
import { Language } from "@/types/chat";

interface SettingsViewProps {
  language: Language;
  onChangeLanguage: (lang: Language) => void;
  health: HealthStatus | null;
  healthLoading: boolean;
  healthError: string | null;
  onRefreshHealth: () => void;
}

export function SettingsView({
  language,
  onChangeLanguage,
  health,
  healthLoading,
  healthError,
  onRefreshHealth,
}: SettingsViewProps) {
  const t = UI_COPY[language].settings;

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-slate-100 text-slate-700">
            <Settings className="h-6 w-6" />
          </div>
          <div className="min-w-0">
            <h2 className="text-xl font-bold text-slate-900">{t.title}</h2>
            <p className="text-sm text-slate-500">{t.subtitle}</p>
          </div>
        </div>

        {/* Language Selection */}
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs sm:p-5">
          <div className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-teal-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              {t.languageSection}
            </h3>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => onChangeLanguage("en")}
              className={`flex items-center justify-between gap-3 rounded-xl border p-4 text-left transition ${
                language === "en"
                  ? "border-teal-600 bg-teal-50/70 text-teal-950"
                  : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              <div className="min-w-0">
                <p className="text-sm font-semibold">{t.englishTitle}</p>
                <p className="text-xs text-slate-500">{t.englishDesc}</p>
              </div>
              {language === "en" && (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-teal-600" />
              )}
            </button>

            <button
              type="button"
              onClick={() => onChangeLanguage("te")}
              className={`flex items-center justify-between gap-3 rounded-xl border p-4 text-left transition ${
                language === "te"
                  ? "border-teal-600 bg-teal-50/70 text-teal-950"
                  : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              <div className="min-w-0">
                <p className="text-sm font-semibold">{t.teluguTitle}</p>
                <p className="text-xs text-slate-500">{t.teluguDesc}</p>
              </div>
              {language === "te" && (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-teal-600" />
              )}
            </button>
          </div>
        </section>

        {/* Live Backend & Supabase Status */}
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4 text-teal-600" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                {t.connectivitySection}
              </h3>
            </div>
            <button
              type="button"
              onClick={onRefreshHealth}
              disabled={healthLoading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${healthLoading ? "animate-spin" : ""}`}
              />
              {t.refresh}
            </button>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium text-slate-700">
                  {t.fastapiLabel}
                </span>
                {healthLoading ? (
                  <span className="text-xs text-slate-500">{t.checking}</span>
                ) : healthError ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    {t.offline}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {t.connected}
                  </span>
                )}
              </div>
              <p className="mt-1.5 break-words text-xs text-slate-500">
                {healthError
                  ? healthError
                  : health
                    ? `${health.service} v${health.version}`
                    : t.waiting}
              </p>
            </div>

            <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-700">
                  <Database className="h-4 w-4 text-slate-500" />
                  {t.supabaseLabel}
                </span>
                {healthLoading ? (
                  <span className="text-xs text-slate-500">{t.checking}</span>
                ) : health?.database_status === "connected" ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {t.connected}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    {health?.database_status || t.unknown}
                  </span>
                )}
              </div>
              <p className="mt-1.5 break-words text-xs text-slate-500">
                {health?.database_detail || t.checkBackendHint}
              </p>
            </div>
          </div>
        </section>

        {/* Healthcare Safety Notice */}
        <section className="flex items-start gap-3 rounded-2xl border border-teal-100 bg-teal-50/60 p-4 text-xs leading-relaxed text-teal-950 sm:p-5">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" />
          <div>
            <p className="font-semibold">{t.safetyTitle}</p>
            <p className="mt-1 text-teal-900">{t.safetyBody}</p>
          </div>
        </section>
      </div>
    </div>
  );
}
