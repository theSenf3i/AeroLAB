import React, { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n/translations";
import type { LogEntry } from "../types/colab";
import { TerminalIcon } from "./AeroIcons";

interface LiveLogsDrawerProps {
  open: boolean;
  onToggle: () => void;
}

export const LiveLogsDrawer: React.FC<LiveLogsDrawerProps> = ({ open, onToggle }) => {
  const { t } = useI18n();
  const [entries, setEntries] = useState<LogEntry[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const es = new EventSource("/api/v1/logs/stream");
    es.addEventListener("log", (ev) => {
      try {
        const parsed = JSON.parse((ev as MessageEvent).data) as LogEntry;
        if (parsed.level === "clear") {
          setEntries([]);
          return;
        }
        setEntries((prev) => {
          const next = [...prev, parsed];
          return next.length > 300 ? next.slice(-300) : next;
        });
      } catch {
        // ignore malformed log chunk
      }
    });
    return () => {
      es.close();
    };
  }, []);

  useEffect(() => {
    if (open && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [entries, open]);

  const handleClear = async () => {
    try {
      await api.clearLogs();
      setEntries([]);
    } catch {
      setEntries([]);
    }
  };

  return (
    <section className="logs-drawer" aria-label={t("liveLogsTitle")}>
      <div className="logs-drawer__bar">
        <button
          type="button"
          className="logs-drawer__toggle"
          onClick={onToggle}
          aria-expanded={open}
        >
          <TerminalIcon size={14} />
          <span>{t("liveLogsTitle")}</span>
          <span className="aero-badge">{entries.length}</span>
        </button>
        <div style={{ display: "flex", gap: 6 }}>
          {open && entries.length > 0 && (
            <button
              type="button"
              className="gel-btn gel-btn--silver"
              style={{ minHeight: 24, padding: "2px 8px", fontSize: 11 }}
              onClick={() => void handleClear()}
            >
              {t("clearLogs")}
            </button>
          )}
          <button
            type="button"
            className="gel-btn gel-btn--silver"
            style={{ minHeight: 24, padding: "2px 8px", fontSize: 11 }}
            onClick={onToggle}
          >
            {open ? t("hideLogs") : t("showLogs")}
          </button>
        </div>
      </div>

      {open && (
        <div ref={scrollRef} className="logs-drawer__body">
          {entries.length === 0 ? (
            <div style={{ color: "var(--text-secondary)", fontSize: 12 }}>{t("noLogsYet")}</div>
          ) : (
            entries.map((item, idx) => (
              <div
                key={`${item.timestamp}-${idx}`}
                style={{
                  color: item.level === "error" ? "#9e1b1b" : "#0e2234",
                  whiteSpace: "pre-wrap",
                  wordBreak: "break-word",
                }}
              >
                <span style={{ color: "#4d708f" }}>[{item.source}] </span>
                {item.message}
              </div>
            ))
          )}
        </div>
      )}
    </section>
  );
};
