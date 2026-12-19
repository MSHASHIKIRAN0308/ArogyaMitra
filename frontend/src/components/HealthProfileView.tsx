"use client";

import React, { useState } from "react";
import {
  Activity,
  CheckCircle2,
  HeartPulse,
  Info,
  Pill,
  Plus,
  ShieldCheck,
  X,
} from "lucide-react";
import { HealthMemoryPanel } from "@/components/HealthMemoryPanel";
import { UI_COPY } from "@/lib/i18n";
import { HealthProfileData, Language } from "@/types/chat";

interface HealthProfileViewProps {
  profile: HealthProfileData;
  language: Language;
  accessToken?: string | null;
  onUpdateProfile: (next: HealthProfileData) => void;
}

export function HealthProfileView({
  profile,
  language,
  accessToken,
  onUpdateProfile,
}: HealthProfileViewProps) {
  const t = UI_COPY[language].profile;
  const [newCondition, setNewCondition] = useState("");
  const [newAllergy, setNewAllergy] = useState("");
  const [newMedication, setNewMedication] = useState("");
  const [savedNotice, setSavedNotice] = useState(false);

  const addItem = (
    field: "conditions" | "allergies" | "medications",
    value: string,
    clear: () => void
  ) => {
    const trimmed = value.trim();
    if (!trimmed) return;
    if (!profile[field].includes(trimmed)) {
      onUpdateProfile({
        ...profile,
        [field]: [...profile[field], trimmed],
      });
    }
    clear();
  };

  const removeItem = (
    field: "conditions" | "allergies" | "medications",
    value: string
  ) => {
    onUpdateProfile({
      ...profile,
      [field]: profile[field].filter((item) => item !== value),
    });
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2500);
  };

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-teal-100 text-teal-700">
              <HeartPulse className="h-6 w-6" />
            </div>
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-slate-900">{t.title}</h2>
              <p className="text-sm text-slate-500">{t.subtitle}</p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800">
            <Info className="h-3.5 w-3.5 shrink-0" />
            {t.badge}
          </span>
        </div>

        <form onSubmit={handleSave} className="space-y-5">
          {/* Basic Details Card */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs sm:p-5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              {t.basicInfo}
            </h3>
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  {t.fullName}
                </label>
                <input
                  type="text"
                  value={profile.fullName}
                  onChange={(e) =>
                    onUpdateProfile({ ...profile, fullName: e.target.value })
                  }
                  placeholder={t.fullNamePlaceholder}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-teal-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  {t.ageGroup}
                </label>
                <select
                  value={profile.ageGroup}
                  onChange={(e) =>
                    onUpdateProfile({ ...profile, ageGroup: e.target.value })
                  }
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-500 focus:outline-none"
                >
                  <option value="">{t.selectAgeGroup}</option>
                  {t.ageOptions.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  {t.bloodGroup}
                </label>
                <select
                  value={profile.bloodGroup}
                  onChange={(e) =>
                    onUpdateProfile({ ...profile, bloodGroup: e.target.value })
                  }
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-500 focus:outline-none"
                >
                  <option value="">{t.selectBloodGroup}</option>
                  {["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"].map(
                    (bg) => (
                      <option key={bg} value={bg}>
                        {bg}
                      </option>
                    )
                  )}
                </select>
              </div>
            </div>
          </section>

          {/* Conditions, Allergies, Medications */}
          <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs sm:p-5">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-teal-600" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                {t.healthHistory}
              </h3>
            </div>

            {/* Conditions */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                {t.conditionsLabel}
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newCondition}
                  onChange={(e) => setNewCondition(e.target.value)}
                  placeholder={t.conditionsPlaceholder}
                  className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() =>
                    addItem("conditions", newCondition, () =>
                      setNewCondition("")
                    )
                  }
                  className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-teal-50 px-3.5 py-2 text-sm font-semibold text-teal-700 hover:bg-teal-100"
                >
                  <Plus className="h-4 w-4" />
                  {t.add}
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {profile.conditions.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-medium text-teal-800"
                  >
                    {item}
                    <button
                      type="button"
                      onClick={() => removeItem("conditions", item)}
                      aria-label={`Remove ${item}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>

            {/* Allergies */}
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                {t.allergiesLabel}
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newAllergy}
                  onChange={(e) => setNewAllergy(e.target.value)}
                  placeholder={t.allergiesPlaceholder}
                  className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() =>
                    addItem("allergies", newAllergy, () => setNewAllergy(""))
                  }
                  className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-teal-50 px-3.5 py-2 text-sm font-semibold text-teal-700 hover:bg-teal-100"
                >
                  <Plus className="h-4 w-4" />
                  {t.add}
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {profile.allergies.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 px-3 py-1 text-xs font-medium text-rose-800"
                  >
                    {item}
                    <button
                      type="button"
                      onClick={() => removeItem("allergies", item)}
                      aria-label={`Remove ${item}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>

            {/* Medications */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-slate-700">
                <Pill className="h-4 w-4 text-emerald-600" />
                {t.medicationsLabel}
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newMedication}
                  onChange={(e) => setNewMedication(e.target.value)}
                  placeholder={t.medicationsPlaceholder}
                  className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() =>
                    addItem("medications", newMedication, () =>
                      setNewMedication("")
                    )
                  }
                  className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-teal-50 px-3.5 py-2 text-sm font-semibold text-teal-700 hover:bg-teal-100"
                >
                  <Plus className="h-4 w-4" />
                  {t.add}
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {profile.medications.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800"
                  >
                    {item}
                    <button
                      type="button"
                      onClick={() => removeItem("medications", item)}
                      aria-label={`Remove ${item}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>
          </section>

          {/* Consent & Save */}
          <section className="space-y-4 rounded-2xl border border-teal-100 bg-teal-50/60 p-4 sm:p-5">
            <label className="flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                checked={profile.consentGiven}
                onChange={(e) =>
                  onUpdateProfile({
                    ...profile,
                    consentGiven: e.target.checked,
                  })
                }
                className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
              />
              <span className="text-sm text-slate-700">
                <strong className="font-semibold text-slate-900">
                  {t.consentTitle}
                </strong>{" "}
                {t.consentText}
              </span>
            </label>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="inline-flex items-center gap-1.5 text-xs text-teal-800">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <span>{t.storageNote}</span>
              </span>
              <button
                type="submit"
                className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-700"
              >
                {savedNotice ? (
                  <>
                    <CheckCircle2 className="h-4 w-4" />
                    {t.savedButton}
                  </>
                ) : (
                  t.saveButton
                )}
              </button>
            </div>
          </section>
        </form>

        <HealthMemoryPanel accessToken={accessToken} language={language} />
      </div>
    </div>
  );
}
