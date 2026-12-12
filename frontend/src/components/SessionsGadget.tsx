import React from "react";
import { useI18n } from "../i18n/translations";
import type { SessionInfo } from "../types/colab";
import { RefreshIcon } from "./AeroIcons";

interface SessionsGadgetProps {
  authenticated: boolean;
  sessions: SessionInfo[];
  selectedSession: string;
  onSelectSession: (name: string) => void;
  onRefresh: () => void;
  onStopSession: (name: string) => void;
}

export const SessionsGadget: React.FC<SessionsGadgetProps> = ({
  authenticated,
  sessions,
  selectedSession,
  onSelectSession,
  onRefresh,
  onStopSession,
}) => {
  const { t } = useI18n();
  return (
    <section className="aero-gadget" aria-label={t("activeSessions")}>
      <div className="gadget-header">
        <h2 className="gadget-title">{t("activeSessions")} ({sessions.length})</h2>
        <button
          type="button"
          className="gel-btn gel-btn--silver orb-btn"
          onClick={onRefresh}
          disabled={!authenticated}
          title={t("refresh")}
          aria-label={t("refresh")}
        >
          <RefreshIcon size={13} />
        </button>
      </div>

      {sessions.length === 0 ? (
        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
          {authenticated ? t("noRunningVm") : t("connectSeeVms")}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {sessions.map((s) => {
            const isSelected = s.name === selectedSession;
            const isBusy = s.status.startsWith("BUSY");
            return (
              <div
                key={s.endpoint}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 6,
                  padding: "6px 8px",
                  borderRadius: 8,
                  border: isSelected ? "1px solid #1686d9" : "1px solid #d0e3f0",
                  background: isSelected ? "#e6f5ff" : "#ffffff",
                }}
              >
                <button
                  type="button"
                  onClick={() => onSelectSession(s.name)}
                  style={{
                    flex: 1,
                    display: "flex",
                    alignItems: "center",
                    gap: 6,
                    background: "none",
                    border: "none",
                    padding: 0,
                    textAlign: "left",
                    cursor: "pointer",
                    color: "var(--text-primary)",
                    minWidth: 0,
                  }}
                >
                  <span className={`status-orb ${isBusy ? "status-orb--busy" : "status-orb--ok"}`} />
                  <span style={{ fontSize: 12.5, fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis" }}>
                    {s.name}
                  </span>
                  <span className="aero-badge">{s.hardware}</span>
                </button>
                <button
                  type="button"
                  className="gel-btn gel-btn--crimson"
                  style={{ minHeight: 24, padding: "2px 8px", fontSize: 11 }}
                  onClick={() => onStopSession(s.name)}
                >
                  {t("stop")}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
