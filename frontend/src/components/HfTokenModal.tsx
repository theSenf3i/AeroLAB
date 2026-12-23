import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n/translations";
import type { HfTokenStatus } from "../types/colab";
import { ExternalLinkIcon, KeyIcon } from "./AeroIcons";

interface HfTokenModalProps {
  open: boolean;
  status: HfTokenStatus;
  onClose: () => void;
  onUpdated: (next: HfTokenStatus) => void;
  onNotify: (msg: string) => void;
}

export const HfTokenModal: React.FC<HfTokenModalProps> = ({
  open,
  status,
  onClose,
  onUpdated,
  onNotify,
}) => {
  const { t } = useI18n();
  const [tokenInput, setTokenInput] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const handleOpenPortal = async () => {
    try {
      const res = await api.openHfPortal();
      onNotify(res.message);
    } catch {
      window.open(status.tokens_url, "_blank", "noopener,noreferrer");
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = tokenInput.trim();
    if (!clean || saving) return;
    setSaving(true);
    try {
      const next = await api.setHfToken(clean);
      onUpdated(next);
      setTokenInput("");
      onNotify(t("hfStatusConfigured"));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const handleClear = async () => {
    setSaving(true);
    try {
      const next = await api.clearHfToken();
      onUpdated(next);
      onNotify(t("hfStatusMissing"));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="aero-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="hf-modal-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="aero-modal">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <KeyIcon size={18} />
            <div>
              <h2 id="hf-modal-title" style={{ margin: 0, fontSize: 16 }}>
                {t("hfModalTitle")}
              </h2>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
                {status.configured
                  ? `${t("hfStatusConfigured")} (${status.masked_token ?? "****"})`
                  : t("hfStatusMissing")}
              </div>
            </div>
          </div>
          <button type="button" className="gel-btn gel-btn--silver" onClick={onClose}>
            {t("close")}
          </button>
        </div>

        <p style={{ margin: "0 0 12px", fontSize: 12.5, lineHeight: 1.5, color: "var(--text-secondary)" }}>
          {t("hfModalDesc")}
        </p>

        <div style={{ marginBottom: 12 }}>
          <button
            type="button"
            className="gel-btn gel-btn--aqua"
            style={{ width: "100%" }}
            onClick={() => void handleOpenPortal()}
          >
            <ExternalLinkIcon size={14} />
            <span>{t("hfOpenPortal")}</span>
          </button>
        </div>

        <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <label htmlFor="hf-token-input" className="sr-only">
            {t("hfModalTitle")}
          </label>
          <input
            id="hf-token-input"
            type="password"
            className="aero-input"
            style={{ fontFamily: "var(--font-mono)" }}
            placeholder={t("hfInputPlaceholder")}
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            autoComplete="off"
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="submit"
              className="gel-btn gel-btn--emerald"
              style={{ flex: 1 }}
              disabled={saving || tokenInput.trim().length < 4}
            >
              {t("hfSaveToken")}
            </button>
            {status.configured && (
              <button
                type="button"
                className="gel-btn gel-btn--crimson"
                disabled={saving}
                onClick={() => void handleClear()}
              >
                {t("hfRemoveToken")}
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
};
