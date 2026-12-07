"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, Copy, ExternalLink, Mail, MessageSquare, X } from "lucide-react";
import {
  getEmailBody,
  getEmailSubject,
  getWhatsappPitch,
  getWhatsappUrl,
  LeadItem,
} from "@/lib/leads";

export interface EmailDialogProps {
  isOpen: boolean;
  onClose: () => void;
  lead: LeadItem | null;
}

type OutreachTab = "email" | "whatsapp";

export function EmailDialog({ isOpen, onClose, lead }: EmailDialogProps): React.ReactElement | null {
  const [prevLead, setPrevLead] = useState<LeadItem | null>(lead);
  const [activeTab, setActiveTab] = useState<OutreachTab>("email");
  const [copied, setCopied] = useState(false);
  const copyBtnRef = useRef<HTMLButtonElement>(null);
  const triggerElementRef = useRef<HTMLElement | null>(null);

  if (lead !== prevLead) {
    setPrevLead(lead);
    setActiveTab("email");
    setCopied(false);
  }

  useEffect(() => {
    if (isOpen) {
      triggerElementRef.current = document.activeElement as HTMLElement | null;
      const timer = setTimeout(() => {
        copyBtnRef.current?.focus();
      }, 40);

      const handleKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") {
          event.preventDefault();
          onClose();
        }
      };

      window.addEventListener("keydown", handleKeyDown);
      return () => {
        clearTimeout(timer);
        window.removeEventListener("keydown", handleKeyDown);
        triggerElementRef.current?.focus();
      };
    }
  }, [isOpen, onClose]);

  if (!isOpen || !lead) return null;

  const subject = getEmailSubject(lead);
  const body = getEmailBody(lead);
  const whatsappMessage = getWhatsappPitch(lead);
  const whatsappUrl = getWhatsappUrl(lead);
  const businessName = lead.business_name || lead["Business Name"] || lead.name || "Business";

  const handleCopy = async () => {
    const fullText =
      activeTab === "email"
        ? `Subject: ${subject}\n\n${body}`
        : whatsappMessage;
    try {
      await navigator.clipboard.writeText(fullText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback if clipboard API is restricted
    }
  };

  const handleTabChange = (tab: OutreachTab) => {
    setActiveTab(tab);
    setCopied(false);
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="email-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 animate-in fade-in duration-200"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="panel p-6 bg-surface border border-border w-full max-w-xl space-y-4 shadow-2xl animate-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="space-y-3 pb-3 border-b border-border">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                {activeTab === "email" ? (
                  <Mail className="w-4 h-4 text-accent" strokeWidth={1.5} />
                ) : (
                  <MessageSquare className="w-4 h-4 text-accent" strokeWidth={1.5} />
                )}
                <h2 id="email-dialog-title" className="text-base font-semibold text-foreground">
                  {activeTab === "email" ? "Outreach Email" : "WhatsApp Outreach"}
                </h2>
              </div>
              <p className="text-xs font-mono text-foreground/60">{businessName}</p>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="p-1 text-foreground/60 hover:text-foreground transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Channel Tabs */}
          <div
            role="tablist"
            aria-label="Outreach channel"
            className="inline-flex border border-border bg-background"
          >
            <button
              id="outreach-tab-email"
              type="button"
              role="tab"
              aria-selected={activeTab === "email"}
              aria-controls="outreach-panel-email"
              onClick={() => handleTabChange("email")}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono uppercase tracking-wider transition-colors cursor-pointer ${
                activeTab === "email"
                  ? "bg-accent-quiet text-accent border-r border-border"
                  : "text-foreground/60 hover:text-foreground border-r border-border"
              }`}
            >
              <Mail className="w-3.5 h-3.5" strokeWidth={1.5} />
              Email
            </button>
            <button
              id="outreach-tab-whatsapp"
              type="button"
              role="tab"
              aria-selected={activeTab === "whatsapp"}
              aria-controls="outreach-panel-whatsapp"
              onClick={() => handleTabChange("whatsapp")}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono uppercase tracking-wider transition-colors cursor-pointer ${
                activeTab === "whatsapp"
                  ? "bg-accent-quiet text-accent"
                  : "text-foreground/60 hover:text-foreground"
              }`}
            >
              <MessageSquare className="w-3.5 h-3.5" strokeWidth={1.5} />
              WhatsApp
            </button>
          </div>
        </div>

        {activeTab === "email" ? (
          <div
            id="outreach-panel-email"
            role="tabpanel"
            aria-labelledby="outreach-tab-email"
            className="space-y-4"
          >
            {/* Subject */}
            <div className="space-y-1">
              <label className="block text-xs uppercase tracking-wider font-mono text-foreground/60">
                Subject
              </label>
              <div className="p-3 bg-surface border border-border text-foreground text-sm font-mono break-words select-all">
                {subject}
              </div>
            </div>

            {/* Body */}
            <div className="space-y-1">
              <label className="block text-xs uppercase tracking-wider font-mono text-foreground/60">
                Body
              </label>
              <pre className="p-3 bg-surface border border-border text-foreground/90 text-xs font-mono whitespace-pre-wrap break-words leading-relaxed max-h-64 overflow-y-auto select-all">
                {body}
              </pre>
            </div>
          </div>
        ) : (
          <div
            id="outreach-panel-whatsapp"
            role="tabpanel"
            aria-labelledby="outreach-tab-whatsapp"
            className="space-y-4"
          >
            {/* Message Preview */}
            <div className="space-y-1">
              <label className="block text-xs uppercase tracking-wider font-mono text-foreground/60">
                Message
              </label>
              <pre className="p-3 bg-background border border-border text-foreground/90 text-xs font-mono whitespace-pre-wrap break-words leading-relaxed max-h-64 overflow-y-auto select-all">
                {whatsappMessage}
              </pre>
            </div>

            {/* Availability Notice when phone is masked or missing */}
            {!whatsappUrl && (
              <div
                role="status"
                className="p-3 bg-surface border border-border text-foreground/60 text-xs font-mono"
              >
                Phone masked or unavailable — copy message to send manually
              </div>
            )}
          </div>
        )}

        {/* Footer actions */}
        <div className="flex flex-wrap items-center justify-end gap-3 pt-3 border-t border-border">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 bg-surface border border-border text-foreground hover:text-white transition-colors text-xs font-mono uppercase tracking-wider cursor-pointer"
          >
            Close
          </button>

          {activeTab === "whatsapp" && whatsappUrl ? (
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-accent-quiet border border-accent/40 text-accent hover:border-accent transition-colors text-xs font-mono uppercase tracking-wider font-semibold"
            >
              <ExternalLink className="w-3.5 h-3.5" strokeWidth={1.5} />
              Open in WhatsApp
            </a>
          ) : activeTab === "whatsapp" ? (
            <button
              type="button"
              disabled
              aria-disabled="true"
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-surface border border-border text-foreground/40 text-xs font-mono uppercase tracking-wider cursor-not-allowed"
            >
              <ExternalLink className="w-3.5 h-3.5" strokeWidth={1.5} />
              Open in WhatsApp
            </button>
          ) : null}

          <button
            ref={copyBtnRef}
            type="button"
            onClick={() => void handleCopy()}
            className="flex items-center gap-1.5 px-4 py-2 bg-white text-black font-semibold hover:bg-zinc-200 transition-colors text-xs font-mono uppercase tracking-wider cursor-pointer"
          >
            {copied ? (
              <>
                <Check className="w-3.5 h-3.5 text-accent" strokeWidth={2} />
                Copied
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" strokeWidth={1.5} />
                {activeTab === "email" ? "Copy email" : "Copy Message"}
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

export default EmailDialog;

