"use client";

import React from "react";
import {
  FileText,
  HeartPulse,
  LogIn,
  LogOut,
  MessageSquare,
  Plus,
  Settings,
  Trash2,
  User,
  X,
} from "lucide-react";
import { ArogyaLogo } from "@/components/ArogyaLogo";
import { UI_COPY } from "@/lib/i18n";
import { ActiveSection, Conversation, Language } from "@/types/chat";

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  activeSection: ActiveSection;
  onSelectSection: (section: ActiveSection) => void;
  conversations: Conversation[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string) => void;
  language: Language;
  userName: string;
  authEmail?: string | null;
  onOpenAuth?: () => void;
  onSignOut?: () => void;
}

export function Sidebar({
  isOpen,
  onClose,
  activeSection,
  onSelectSection,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
  language,
  userName,
  authEmail,
  onOpenAuth,
  onSignOut,
}: SidebarProps) {
  const copy = UI_COPY[language];

  const navItems: {
    id: ActiveSection;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    { id: "chat", label: copy.navChat, icon: MessageSquare },
    { id: "profile", label: copy.navProfile, icon: HeartPulse },
    { id: "reports", label: copy.navReports, icon: FileText },
    { id: "settings", label: copy.navSettings, icon: Settings },
  ];

  const handleNavClick = (section: ActiveSection) => {
    onSelectSection(section);
    onClose();
  };

  return (
    <>
      {/* Mobile / Tablet Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/40 backdrop-blur-xs lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Sidebar Drawer */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-teal-100/80 bg-white transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          isOpen ? "translate-x-0 shadow-xl" : "-translate-x-full"
        }`}
        aria-label="Main navigation"
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-4">
          <div className="flex items-center gap-3 min-w-0">
            <ArogyaLogo size={38} className="shrink-0" />
            <div className="min-w-0">
              <p className="truncate text-base font-bold tracking-tight text-slate-900">
                ArogyaMitra
              </p>
              <p className="truncate text-[11px] font-medium text-teal-700">
                {copy.tagline}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* New Chat Action */}
        <div className="p-3">
          <button
            type="button"
            onClick={() => {
              onNewChat();
              onSelectSection("chat");
              onClose();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-teal-700 active:scale-[0.99]"
          >
            <Plus className="h-4 w-4" />
            {copy.newChat}
          </button>
        </div>

        {/* Navigation Sections */}
        <nav className="px-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavClick(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-teal-50 text-teal-800"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? "text-teal-600" : "text-slate-400"
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Recent Conversations */}
        <div className="mt-5 flex min-h-0 flex-1 flex-col border-t border-slate-100 px-3 pt-4">
          <div className="mb-2 flex items-center justify-between px-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              {copy.recentConversations}
            </span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">
              {copy.uiOnlyBadge}
            </span>
          </div>

          <div className="flex-1 space-y-1 overflow-y-auto pr-1">
            {conversations.length === 0 ? (
              <p className="px-2 py-3 text-xs text-slate-400">
                {copy.noConversations}
              </p>
            ) : (
              conversations.map((conv) => {
                const isSelected =
                  activeSection === "chat" && conv.id === activeConversationId;
                return (
                  <div
                    key={conv.id}
                    className={`group flex items-center justify-between gap-1 rounded-xl px-2.5 py-2 text-sm transition ${
                      isSelected
                        ? "bg-teal-50/90 text-teal-900 font-medium"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        onSelectConversation(conv.id);
                        onSelectSection("chat");
                        onClose();
                      }}
                      className="flex min-w-0 flex-1 items-center gap-2 text-left"
                    >
                      <MessageSquare className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span className="truncate">{conv.title}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteConversation(conv.id)}
                      className="rounded-md p-1 text-slate-400 opacity-100 transition hover:bg-rose-50 hover:text-rose-600 lg:opacity-0 lg:group-hover:opacity-100"
                      aria-label={`Delete ${conv.title}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* User Profile & Auth Footer */}
        <div className="border-t border-slate-100 p-3 space-y-2">
          <button
            type="button"
            onClick={() => handleNavClick("profile")}
            className="flex w-full items-center gap-3 rounded-xl p-2 text-left transition hover:bg-slate-50"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <User className="h-4 w-4" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-slate-800">
                {userName || authEmail || copy.guestUser}
              </p>
              <p className="truncate text-xs text-slate-500">
                {authEmail ? "Synced with Supabase" : copy.personalHealthSpace}
              </p>
            </div>
          </button>

          {authEmail ? (
            <button
              type="button"
              onClick={onSignOut}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign Out</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={onOpenAuth}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50/70 px-3 py-1.5 text-xs font-semibold text-teal-800 transition hover:bg-teal-100"
            >
              <LogIn className="h-3.5 w-3.5" />
              <span>Sign In to Save History</span>
            </button>
          )}
        </div>
      </aside>
    </>
  );
}
