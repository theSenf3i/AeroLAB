import React from "react";
import { useI18n } from "../i18n/translations";
import type { UsageData } from "../types/colab";
import { RefreshIcon } from "./AeroIcons";

interface QuotaGadgetProps {
  authenticated: boolean;
  usage: UsageData | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
  onOpenAccount: () => void;
}

function formatRemaining(hours: number | null, fallback: string): string {
  if (hours === null) return fallback;
  const totalMin = Math.max(0, Math.round(hours * 60));
  const h = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  return `~${h}h ${String(m).padStart(2, "0")}m`;
}

function formatSyncTime(iso: string, locale: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "--:--";
  return dt.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export const QuotaGadget: React.FC<QuotaGadgetProps> = ({
  authenticated,
  usage,
  loading,
  error,
  onRefresh,
  onOpenAccount,
}) => {
  const { lang, t } = useI18n();
  const locale = lang === "pt" ? "pt-BR" : "en-US";

  if (!authenticated) {
    return (
      <section className="aero-gadget" aria-label={t("computeUnits")}>
        <div className="gadget-header">
          <h2 className="gadget-title">{t("computeUnits")}</h2>
          <span className="status-orb status-orb--off" />
        </div>
        <div className="quota-hero">
          <img src="/assets/cu-coin-orb.png" alt="" className="quota-orb-img" />
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
            {t("connectQuotaHint")}
          </div>
        </div>
        <button type="button" className="gel-btn gel-btn--aqua" style={{ width: "100%" }} onClick={onOpenAccount}>
          {t("connectAccount")}
        </button>
      </section>
    );
  }

  const fill = usage ? Math.min(100, Math.max(0, usage.fill_percent)) : 0;
  const fillTier =
    fill > 50 ? "liquid-meter__fill--healthy" : fill >= 20 ? "liquid-meter__fill--warning" : "liquid-meter__fill--critical";
  const isConsuming = Boolean(usage && usage.rate_hourly > 0);

  const points = usage?.history ?? [];
  let sparkPath = "";
  if (points.length >= 2) {
    const vals = points.map((p) => p.balance);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const span = maxV - minV || 1;
    sparkPath = points
      .map((p, idx) => {
        const x = (idx / (points.length - 1)) * 220;
        const y = 24 - ((p.balance - minV) / span) * 20;
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }

  return (
    <section className="aero-gadget" aria-label={t("computeUnits")}>
      <div className="gadget-header">
        <h2 className="gadget-title">{t("computeUnits")}</h2>
        <button
          type="button"
          className="gel-btn gel-btn--silver orb-btn"
          onClick={onRefresh}
          disabled={loading}
          title={t("syncNow")}
          aria-label={t("syncNow")}
        >
          <RefreshIcon size={13} />
        </button>
      </div>

      <div className="quota-hero">
        <img src="/assets/cu-coin-orb.png" alt={t("computeUnits")} className="quota-orb-img" />
        <div>
          <div className="quota-balance tabular-nums">
            {usage ? `${usage.balance.toFixed(2)} CU` : loading ? t("syncing") : "-- CU"}
          </div>
          <div className="quota-rate tabular-nums">
            {usage ? `${t("rateLabel")}: ${usage.rate_hourly.toFixed(2)} CU/hr` : t("waitingData")}
          </div>
        </div>
      </div>

      <div
        className="liquid-meter"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(fill)}
        aria-label="Nivel sincronizado de Compute Units"
      >
        <div
          className={`liquid-meter__fill ${fillTier} ${isConsuming ? "liquid-meter__fill--active" : ""}`}
          style={{ width: `${fill}%` }}
        />
      </div>

      {usage && (
        <div className="quota-meta-grid">
          <div>
            {t("estimate")}
            <span className="quota-meta-val tabular-nums">{formatRemaining(usage.estimated_hours_remaining, t("noActiveBurn"))}</span>
          </div>
          <div>
            {t("assignments")}
            <span className="quota-meta-val tabular-nums">{usage.assignments_count} {t("activeSuffix")}</span>
          </div>
          <div>
            {t("syncedPeak")}
            <span className="quota-meta-val tabular-nums">{usage.peak_balance.toFixed(2)} CU</span>
          </div>
          <div>
            {t("updatedAt")}
            <span className="quota-meta-val tabular-nums">{formatSyncTime(usage.synced_at, locale)}</span>
          </div>
        </div>
      )}

      {sparkPath && (
        <div className="sparkline-wrap" title="Historico recente nesta sessao">
          <svg width="100%" height="26" viewBox="0 0 220 26" preserveAspectRatio="none" aria-hidden="true">
            <path d={sparkPath} fill="none" stroke="#1084d0" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </div>
      )}

      {error && (
        <div role="status" style={{ marginTop: 8, fontSize: 11.5, color: "#9e1b1b", fontWeight: 600 }}>
          {error}
        </div>
      )}
    </section>
  );
};
