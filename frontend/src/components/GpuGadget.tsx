import React, { useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n/translations";
import type { GpuTelemetry } from "../types/colab";
import { ChipIcon, RefreshIcon } from "./AeroIcons";

interface GpuGadgetProps {
  selectedSession: string;
  gpu: GpuTelemetry | null;
  probing: boolean;
  onProbe: () => void;
  onUpdated: (next: GpuTelemetry) => void;
  onRestartKernel: () => void;
  onNotify: (msg: string) => void;
}

export const GpuGadget: React.FC<GpuGadgetProps> = ({
  selectedSession,
  gpu,
  probing,
  onProbe,
  onUpdated,
  onRestartKernel,
  onNotify,
}) => {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const [gpuName, setGpuName] = useState("");
  const [totalMib, setTotalMib] = useState("");
  const [reqMib, setReqMib] = useState("");

  const hasUsage = Boolean(gpu && gpu.vram_used_mib !== null && gpu.vram_total_mib !== null && gpu.vram_total_mib > 0);
  const usedPct = hasUsage && gpu && gpu.vram_total_mib ? Math.round(((gpu.vram_used_mib ?? 0) / gpu.vram_total_mib) * 100) : 0;
  const fillTier =
    usedPct < 65 ? "liquid-meter__fill--healthy" : usedPct < 88 ? "liquid-meter__fill--warning" : "liquid-meter__fill--critical";

  const openConfig = () => {
    setGpuName(gpu?.gpu_name ?? "");
    setTotalMib(gpu?.vram_total_mib !== null && gpu?.vram_total_mib !== undefined ? String(gpu.vram_total_mib) : "");
    setReqMib(gpu?.vram_required_mib !== null && gpu?.vram_required_mib !== undefined ? String(gpu.vram_required_mib) : "");
    setEditing((prev) => !prev);
  };

  const handleSaveManual = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const next = await api.configureGpu({
        gpu_name: gpuName.trim() || null,
        vram_total_mib: totalMib.trim() ? Number(totalMib) : null,
        vram_required_mib: reqMib.trim() ? Number(reqMib) : null,
      });
      onUpdated(next);
      setEditing(false);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const handleReset = async () => {
    try {
      const next = await api.resetGpu();
      onUpdated(next);
      setEditing(false);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <section className="aero-gadget" aria-label={t("gpuMonitor")}>
      <div className="gadget-header">
        <h2 className="gadget-title" style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <ChipIcon size={13} />
          <span>{t("gpuMonitor")}</span>
        </h2>
        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <span
            className={`status-orb ${gpu?.configured ? (gpu.source === "nvidia-smi" ? "status-orb--ok" : "status-orb--busy") : "status-orb--off"}`}
          />
          <button
            type="button"
            className="gel-btn gel-btn--silver orb-btn"
            style={{ width: 26, height: 26 }}
            disabled={!selectedSession || probing}
            onClick={onProbe}
            title={t("gpuDetectBtn")}
            aria-label={t("gpuDetectBtn")}
          >
            <RefreshIcon size={12} />
          </button>
        </div>
      </div>

      {!gpu || !gpu.configured ? (
        <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>
          {t("gpuUnconfigured")}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 8 }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
            <span style={{ color: "var(--text-secondary)" }}>{t("gpuNameLabel")}</span>
            <strong style={{ color: "#0b243b" }}>{gpu.gpu_name ?? "null"}</strong>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
            <span style={{ color: "var(--text-secondary)" }}>{t("gpuVramLabel")}</span>
            <span className="tabular-nums" style={{ fontWeight: 600 }}>
              {gpu.vram_used_mib !== null && gpu.vram_total_mib !== null
                ? `${gpu.vram_used_mib} / ${gpu.vram_total_mib} MiB`
                : gpu.vram_total_mib !== null
                  ? `-- / ${gpu.vram_total_mib} MiB`
                  : "null"}
            </span>
          </div>
          {hasUsage && (
            <div className="liquid-meter" style={{ height: 12 }}>
              <div className={`liquid-meter__fill ${fillTier}`} style={{ width: `${usedPct}%` }} />
            </div>
          )}
          {gpu.vram_required_mib !== null && (
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, color: "var(--text-secondary)" }}>
              <span>{t("gpuTargetReq")}</span>
              <span className="tabular-nums">{gpu.vram_required_mib} MiB</span>
            </div>
          )}
          {gpu.temp_c !== null && gpu.util_pct !== null && (
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, color: "var(--text-secondary)" }}>
              <span>Temp: {gpu.temp_c} C</span>
              <span>Util: {gpu.util_pct}%</span>
            </div>
          )}
        </div>
      )}

      {editing && (
        <form onSubmit={handleSaveManual} style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 8 }}>
          <input
            type="text"
            className="aero-input"
            style={{ padding: "5px 8px", fontSize: 12 }}
            placeholder={t("gpuNamePlaceholder")}
            value={gpuName}
            onChange={(e) => setGpuName(e.target.value)}
          />
          <input
            type="number"
            className="aero-input"
            style={{ padding: "5px 8px", fontSize: 12 }}
            placeholder={t("gpuTotalPlaceholder")}
            value={totalMib}
            onChange={(e) => setTotalMib(e.target.value)}
          />
          <input
            type="number"
            className="aero-input"
            style={{ padding: "5px 8px", fontSize: 12 }}
            placeholder={t("gpuReqPlaceholder")}
            value={reqMib}
            onChange={(e) => setReqMib(e.target.value)}
          />
          <div style={{ display: "flex", gap: 5 }}>
            <button type="submit" className="gel-btn gel-btn--aqua" style={{ flex: 1, minHeight: 26, fontSize: 11.5 }}>
              {t("save")}
            </button>
            <button
              type="button"
              className="gel-btn gel-btn--silver"
              style={{ minHeight: 26, fontSize: 11.5 }}
              onClick={() => void handleReset()}
            >
              {t("gpuResetBtn")}
            </button>
          </div>
        </form>
      )}

      <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
        <button
          type="button"
          className="gel-btn gel-btn--aqua"
          style={{ flex: 1, minHeight: 26, padding: "3px 8px", fontSize: 11.5 }}
          disabled={!selectedSession || probing}
          onClick={onProbe}
        >
          {probing ? t("gpuProbing") : t("gpuDetectBtn")}
        </button>
        <button
          type="button"
          className="gel-btn gel-btn--silver"
          style={{ minHeight: 26, padding: "3px 8px", fontSize: 11.5 }}
          onClick={openConfig}
        >
          {t("gpuConfigBtn")}
        </button>
        {selectedSession && (
          <button
            type="button"
            className="gel-btn gel-btn--silver"
            style={{ width: "100%", minHeight: 26, padding: "3px 8px", fontSize: 11.5 }}
            onClick={onRestartKernel}
          >
            {t("gpuRestartKernel")}
          </button>
        )}
      </div>
    </section>
  );
};
