import React, { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { useI18n } from "../i18n/translations";
import type { RemoteFileItem, SessionInfo } from "../types/colab";
import { ArrowLeftIcon, DownloadIcon, ExternalLinkIcon, EyeIcon, FolderIcon, RefreshIcon, TrashIcon } from "../components/AeroIcons";

interface SessionsViewProps {
  authenticated: boolean;
  sessions: SessionInfo[];
  selectedSession: string;
  onSelectSession: (name: string) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export const SessionsView: React.FC<SessionsViewProps> = ({
  authenticated,
  sessions,
  selectedSession,
  onSelectSession,
  onRefresh,
  onNotify,
}) => {
  const { t } = useI18n();
  const [confirmAll, setConfirmAll] = useState(false);
  const [browsePath, setBrowsePath] = useState("/content");
  const [pathHistory, setPathHistory] = useState<string[]>([]);
  const [files, setFiles] = useState<RemoteFileItem[]>([]);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [previewItem, setPreviewItem] = useState<RemoteFileItem | null>(null);
  const [previewText, setPreviewText] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const uploadRef = useRef<HTMLInputElement | null>(null);

  const isTextLikeFile = (name: string): boolean => {
    const lower = name.toLowerCase();
    return [".json", ".jsonl", ".txt", ".md", ".log", ".py", ".yaml", ".yml", ".csv"].some((ext) =>
      lower.endsWith(ext),
    );
  };

  useEffect(() => {
    if (!previewItem) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setPreviewItem(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [previewItem]);

  const handleOpenPreview = async (item: RemoteFileItem) => {
    setPreviewItem(item);
    setPreviewText(null);
    setPreviewError(null);
    if (!selectedSession || item.is_image || item.is_video || !isTextLikeFile(item.name)) {
      return;
    }
    setPreviewLoading(true);
    try {
      const res = await fetch(api.getRemoteFileUrl(selectedSession, item.path, false));
      if (!res.ok) {
        throw new Error(`Falha ao carregar arquivo (HTTP ${res.status})`);
      }
      setPreviewText(await res.text());
    } catch (err) {
      setPreviewError(err instanceof Error ? err.message : String(err));
    } finally {
      setPreviewLoading(false);
    }
  };

  const loadFiles = async (targetPath: string, options?: { pushHistory?: boolean }) => {
    if (!authenticated || !selectedSession) return;
    setLoadingFiles(true);
    try {
      const list = await api.listRemoteFiles(selectedSession, targetPath);
      if (options?.pushHistory && targetPath !== browsePath) {
        setPathHistory((prev) => [...prev, browsePath]);
      }
      setFiles(list);
      setBrowsePath(targetPath);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setLoadingFiles(false);
    }
  };

  useEffect(() => {
    setPathHistory([]);
    if (authenticated && selectedSession) {
      void loadFiles("/content");
    } else {
      setFiles([]);
    }
  }, [authenticated, selectedSession]);

  const handleStopAll = async () => {
    if (!confirmAll) {
      setConfirmAll(true);
      return;
    }
    setConfirmAll(false);
    try {
      const res = await api.stopAllSessions();
      onNotify(res.message);
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedSession) return;
    try {
      const res = await api.uploadRemoteFile(selectedSession, browsePath, file);
      onNotify(res.message);
      await loadFiles(browsePath);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      e.target.value = "";
    }
  };

  const parentDir = (() => {
    const clean = browsePath.replace(/\/+$/, "");
    const idx = clean.lastIndexOf("/");
    return idx > 0 ? clean.slice(0, idx) : "/content";
  })();

  const handleGoBack = () => {
    if (loadingFiles || !selectedSession) return;
    if (pathHistory.length > 0) {
      const prevPath = pathHistory[pathHistory.length - 1];
      setPathHistory((prev) => prev.slice(0, -1));
      void loadFiles(prevPath);
      return;
    }
    if (browsePath !== "/content") {
      void loadFiles(parentDir);
    }
  };

  const breadcrumbs = (() => {
    const parts = browsePath.split("/").filter(Boolean);
    return parts.map((segment, index) => ({
      label: segment,
      path: "/" + parts.slice(0, index + 1).join("/"),
    }));
  })();

  return (
    <div className="aero-pane view-pane">
      <div className="view-topbar">
        <div className="view-topbar-group">
          <strong style={{ fontSize: 13, color: "#12426e" }}>{t("sessionsTitle")}</strong>
          <button
            type="button"
            className="gel-btn gel-btn--silver"
            disabled={!authenticated}
            onClick={() => void onRefresh()}
          >
            <RefreshIcon size={13} />
            <span>{t("refresh")}</span>
          </button>
        </div>

        <div className="view-topbar-group">
          {sessions.length > 0 && (
            <button
              type="button"
              className="gel-btn gel-btn--crimson"
              onClick={() => void handleStopAll()}
            >
              {confirmAll ? t("confirmStopAll") : t("stopAll")}
            </button>
          )}
        </div>
      </div>

      <div className="sessions-scroll">
        <div style={{ border: "1px solid #cbe0ee", borderRadius: 8, overflow: "hidden" }}>
          <table className="aero-table">
            <thead>
              <tr>
                <th>Sessao</th>
                <th>Hardware</th>
                <th>Shape</th>
                <th>Status</th>
                <th>Acoes</th>
              </tr>
            </thead>
            <tbody>
              {sessions.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: "center", color: "var(--text-secondary)", padding: 18 }}>
                    {authenticated
                      ? "Nenhuma sessao ativa no servidor Colab."
                      : "Conecte sua conta para visualizar suas sessoes."}
                  </td>
                </tr>
              ) : (
                sessions.map((s) => (
                  <tr key={s.endpoint} style={{ background: s.name === selectedSession ? "#eef7fe" : "#ffffff" }}>
                    <td>
                      <div style={{ fontWeight: 700 }}>
                        {s.name} {s.is_orphan && <span className="aero-badge">orfa</span>}
                      </div>
                      <div style={{ fontSize: 11, color: "var(--text-secondary)", fontFamily: "var(--font-mono)" }}>
                        {s.endpoint}
                      </div>
                    </td>
                    <td>{s.hardware}</td>
                    <td>{s.shape}</td>
                    <td>
                      <span className="aero-badge">
                        <span className={`status-orb ${s.status.startsWith("BUSY") ? "status-orb--busy" : "status-orb--ok"}`} />
                        {s.status}
                      </span>
                      {s.last_execution && (
                        <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 3 }}>
                          {s.last_execution}
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                        <button
                          type="button"
                          className="gel-btn gel-btn--silver"
                          style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                          onClick={() => onSelectSession(s.name)}
                        >
                          {t("selectSession")}
                        </button>
                        <button
                          type="button"
                          className="gel-btn gel-btn--aqua"
                          style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                          onClick={() =>
                            void api
                              .openSessionWeb(s.name)
                              .then((r) => onNotify(r.message))
                              .catch((err) => onNotify(err instanceof Error ? err.message : String(err)))
                          }
                        >
                          <ExternalLinkIcon size={12} />
                          <span>{t("colabWeb")}</span>
                        </button>
                        <button
                          type="button"
                          className="gel-btn gel-btn--silver"
                          style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                          onClick={() =>
                            void api
                              .restartKernel(s.name)
                              .then((r) => onNotify(r.message))
                              .catch((err) => onNotify(err instanceof Error ? err.message : String(err)))
                          }
                        >
                          {t("restart")}
                        </button>
                        <a
                          href={`/api/v1/sessions/${encodeURIComponent(s.name)}/log-export?fmt=ipynb`}
                          className="gel-btn gel-btn--silver"
                          style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5, textDecoration: "none" }}
                        >
                          {t("exportIpynb")}
                        </a>
                        <button
                          type="button"
                          className="gel-btn gel-btn--crimson"
                          style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                          onClick={() =>
                            void api
                              .stopSession(s.name)
                              .then(async (r) => {
                                onNotify(r.message);
                                await onRefresh();
                              })
                              .catch((err) => onNotify(err instanceof Error ? err.message : String(err)))
                          }
                        >
                          {t("stop")}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <section style={{ border: "1px solid #cbe0ee", borderRadius: 8, overflow: "hidden" }}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              padding: "8px 12px",
              background: "#eaf4fc",
              borderBottom: "1px solid #c2daeb",
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
              <button
                type="button"
                className="gel-btn gel-btn--silver"
                style={{ minHeight: 26, padding: "2px 9px", fontSize: 11.5 }}
                disabled={!selectedSession || loadingFiles || (pathHistory.length === 0 && browsePath === "/content")}
                title="Voltar para a pasta anterior"
                onClick={handleGoBack}
              >
                <ArrowLeftIcon size={13} />
                <span>{t("back")}</span>
              </button>
              <FolderIcon size={15} />
              <strong style={{ fontSize: 12.5, color: "#154672" }}>
                {t("vmFiles")} ({selectedSession || "-"})
              </strong>
              <nav aria-label="Caminho atual na VM" style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 3 }}>
                {breadcrumbs.map((crumb) => {
                  const isCurrent = crumb.path === browsePath;
                  return (
                    <React.Fragment key={crumb.path}>
                      <span style={{ color: "#6889a6", fontSize: 12 }}>/</span>
                      <button
                        type="button"
                        disabled={!selectedSession || loadingFiles || isCurrent}
                        onClick={() => void loadFiles(crumb.path, { pushHistory: true })}
                        style={{
                          border: "none",
                          background: isCurrent ? "#d9eefa" : "transparent",
                          borderRadius: 4,
                          padding: "1px 5px",
                          fontFamily: "var(--font-mono)",
                          fontSize: 12,
                          fontWeight: isCurrent ? 700 : 600,
                          color: isCurrent ? "#0b2a46" : "#0e66b0",
                          cursor: isCurrent ? "default" : "pointer",
                          textDecoration: isCurrent ? "none" : "underline",
                        }}
                      >
                        {crumb.label}
                      </button>
                    </React.Fragment>
                  );
                })}
              </nav>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <button
                type="button"
                className="gel-btn gel-btn--silver"
                style={{ minHeight: 26, padding: "2px 9px", fontSize: 11.5 }}
                disabled={!selectedSession || loadingFiles || browsePath === "/content"}
                onClick={() => void loadFiles(parentDir, { pushHistory: true })}
              >
                {t("folderUp")}
              </button>
              <button
                type="button"
                className="gel-btn gel-btn--silver"
                style={{ minHeight: 26, padding: "2px 9px", fontSize: 11.5 }}
                disabled={!selectedSession || loadingFiles}
                onClick={() => void loadFiles(browsePath)}
              >
                {t("reload")}
              </button>
              <input
                ref={uploadRef}
                type="file"
                style={{ display: "none" }}
                onChange={(e) => void handleUploadFile(e)}
              />
              <button
                type="button"
                className="gel-btn gel-btn--aqua"
                style={{ minHeight: 26, padding: "2px 9px", fontSize: 11.5 }}
                disabled={!selectedSession}
                onClick={() => uploadRef.current?.click()}
              >
                {t("uploadFile")}
              </button>
            </div>
          </div>

          <div style={{ padding: 10, background: "#ffffff" }}>
            {files.length === 0 ? (
              <div style={{ fontSize: 12, color: "var(--text-secondary)", padding: 8 }}>
                {loadingFiles ? "Carregando arquivos..." : "Pasta vazia ou nenhuma sessao selecionada."}
              </div>
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 6 }}>
                {files.map((item) => (
                  <div
                    key={item.path}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: 6,
                      padding: "6px 8px",
                      borderRadius: 7,
                      border: "1px solid #d4e6f2",
                      background: "#f8fcff",
                    }}
                  >
                    {item.is_dir ? (
                      <button
                        type="button"
                        onClick={() => void loadFiles(item.path, { pushHistory: true })}
                        style={{
                          flex: 1,
                          display: "flex",
                          alignItems: "center",
                          gap: 6,
                          border: "none",
                          background: "none",
                          padding: 0,
                          cursor: "pointer",
                          textAlign: "left",
                          fontWeight: 600,
                          fontSize: 12.5,
                          color: "#0e66b0",
                        }}
                      >
                        <FolderIcon size={14} />
                        <span>{item.name}/</span>
                      </button>
                    ) : (
                      <span
                        style={{
                          flex: 1,
                          minWidth: 0,
                          fontSize: 12,
                          fontFamily: "var(--font-mono)",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                        title={item.path}
                      >
                        {item.name}
                      </span>
                    )}

                    {!item.is_dir && selectedSession && (
                      <div style={{ display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
                        <button
                          type="button"
                          className="gel-btn gel-btn--aqua orb-btn"
                          style={{ width: 25, height: 25 }}
                          title={`Visualizar ${item.name}`}
                          aria-label={`Visualizar ${item.name}`}
                          onClick={() => void handleOpenPreview(item)}
                        >
                          <EyeIcon size={12} />
                        </button>
                        <a
                          href={api.getRemoteFileUrl(selectedSession, item.path, true)}
                          download={item.name}
                          className="gel-btn gel-btn--silver orb-btn"
                          style={{ width: 25, height: 25, textDecoration: "none" }}
                          title={`Baixar ${item.name}`}
                          aria-label={`Baixar ${item.name}`}
                        >
                          <DownloadIcon size={12} />
                        </a>
                        <button
                          type="button"
                          className="gel-btn gel-btn--crimson orb-btn"
                          style={{ width: 25, height: 25 }}
                          title={`Remover ${item.name}`}
                          aria-label={`Remover ${item.name}`}
                          onClick={() =>
                            void api
                              .deleteRemoteFile(selectedSession, item.path)
                              .then(async (r) => {
                                onNotify(r.message);
                                await loadFiles(browsePath);
                              })
                              .catch((err) => onNotify(err instanceof Error ? err.message : String(err)))
                          }
                        >
                          <TrashIcon size={11} />
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>

      {previewItem && selectedSession && (
        <div
          className="aero-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="file-preview-title"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setPreviewItem(null);
          }}
        >
          <div className="aero-modal" style={{ maxWidth: 820 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, marginBottom: 10 }}>
              <div style={{ minWidth: 0 }}>
                <h2
                  id="file-preview-title"
                  style={{ margin: 0, fontSize: 15, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                >
                  {previewItem.name}
                </h2>
                <div style={{ fontSize: 11.5, color: "var(--text-secondary)", fontFamily: "var(--font-mono)" }}>
                  {previewItem.path}
                </div>
              </div>
              <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                <a
                  href={api.getRemoteFileUrl(selectedSession, previewItem.path, true)}
                  download={previewItem.name}
                  className="gel-btn gel-btn--aqua"
                  style={{ textDecoration: "none" }}
                >
                  <DownloadIcon size={13} />
                  <span>Baixar</span>
                </a>
                <button type="button" className="gel-btn gel-btn--silver" onClick={() => setPreviewItem(null)}>
                  Fechar
                </button>
              </div>
            </div>

            {previewItem.is_image ? (
              <div style={{ display: "flex", justifyContent: "center", background: "#f2f8fc", borderRadius: 8, padding: 10, border: "1px solid #cbe0ee" }}>
                <img
                  src={api.getRemoteFileUrl(selectedSession, previewItem.path, false)}
                  alt={previewItem.name}
                  style={{ maxWidth: "100%", maxHeight: "65vh", borderRadius: 6, objectFit: "contain" }}
                />
              </div>
            ) : previewItem.is_video ? (
              <div style={{ display: "flex", justifyContent: "center", background: "#f2f8fc", borderRadius: 8, padding: 10, border: "1px solid #cbe0ee" }}>
                <video
                  src={api.getRemoteFileUrl(selectedSession, previewItem.path, false)}
                  controls
                  autoPlay
                  style={{ maxWidth: "100%", maxHeight: "65vh", borderRadius: 6 }}
                />
              </div>
            ) : isTextLikeFile(previewItem.name) ? (
              <pre className="chat-pre" style={{ maxHeight: "60vh", overflowY: "auto", margin: 0 }}>
                {previewLoading ? "Baixando conteudo da VM..." : previewError ?? previewText ?? ""}
              </pre>
            ) : (
              <div style={{ padding: 16, textAlign: "center", fontSize: 13, color: "var(--text-secondary)" }}>
                Pre-visualizacao indisponivel para este formato binario. Use o botao Baixar acima.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
