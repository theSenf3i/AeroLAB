import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { CopyIcon, PromptIcon, RefreshIcon, TrashIcon } from "../components/AeroIcons";
import { useI18n } from "../i18n/translations";
import type { ModelKind, ModelManifest, SessionInfo } from "../types/colab";

interface ModelsViewProps {
  authenticated: boolean;
  sessions: SessionInfo[];
  selectedSession: string;
  onSelectSession: (name: string) => void;
  onOpenPrompts: () => void;
  onOpenLogs: () => void;
  onGpuRefresh: () => void;
  onNotify: (msg: string) => void;
}

export const ModelsView: React.FC<ModelsViewProps> = ({
  authenticated,
  sessions,
  selectedSession,
  onSelectSession,
  onOpenPrompts,
  onOpenLogs,
  onGpuRefresh,
  onNotify,
}) => {
  const { lang, t } = useI18n();
  const [models, setModels] = useState<ModelManifest[]>([]);
  const [loading, setLoading] = useState(false);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  const [name, setName] = useState("");
  const [kind, setKind] = useState<ModelKind>("huggingface");
  const [hfRepo, setHfRepo] = useState("");
  const [requiresToken, setRequiresToken] = useState(false);
  const [gpuTarget, setGpuTarget] = useState("");
  const [vramReq, setVramReq] = useState("");
  const [installCmd, setInstallCmd] = useState("");
  const [startCmd, setStartCmd] = useState("");
  const [port, setPort] = useState("");
  const [description, setDescription] = useState("");

  const loadModels = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.listModels();
      setModels(list);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    void loadModels();
  }, [loadModels]);

  useEffect(() => {
    const es = new EventSource("/api/v1/models/events");
    es.addEventListener("models_changed", () => {
      void loadModels();
      onGpuRefresh();
    });
    return () => {
      es.close();
    };
  }, [loadModels, onGpuRefresh]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      const created = await api.createModelPreset({
        name: name.trim(),
        kind,
        hf_repo: hfRepo.trim() || undefined,
        requires_hf_token: requiresToken,
        gpu_target: gpuTarget.trim() || null,
        vram_required_mib: vramReq.trim() ? Number(vramReq) : null,
        install_command: installCmd.trim() || undefined,
        start_command: startCmd.trim() || undefined,
        port: port.trim() ? Number(port) : null,
        description: description.trim(),
      });
      setShowAdd(false);
      setName("");
      setHfRepo("");
      setGpuTarget("");
      setVramReq("");
      setInstallCmd("");
      setStartCmd("");
      setPort("");
      setDescription("");
      if (created.gpu_target || created.vram_required_mib) {
        await api.configureGpu({
          gpu_name: created.gpu_target ?? null,
          vram_required_mib: created.vram_required_mib ?? null,
        });
        onGpuRefresh();
      }
      if (selectedSession) {
        onOpenLogs();
        const res = await api.syncModel(created.id, {
          session: selectedSession,
          install_if_missing: true,
          start_after_install: false,
        });
        onNotify(`${created.name}: ${res.message}`);
      } else {
        onNotify(`${created.name} adicionado.`);
      }
      await loadModels();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const handleSync = async (item: ModelManifest, installIfMissing: boolean, startAfter = false) => {
    if (!selectedSession || syncingId) return;
    setSyncingId(item.id);
    if (installIfMissing || startAfter) {
      onOpenLogs();
    }
    try {
      const res = await api.syncModel(item.id, {
        session: selectedSession,
        install_if_missing: installIfMissing,
        start_after_install: startAfter,
      });
      onNotify(`${item.name}: ${res.message}`);
      await loadModels();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setSyncingId(null);
    }
  };

  const handleExport = async (item: ModelManifest) => {
    try {
      const payload = await api.exportModelManifest(item.id);
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      onNotify(`${item.name}: JSON copiado.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const handleDelete = async (item: ModelManifest) => {
    try {
      const res = await api.deleteModelPreset(item.id);
      onNotify(res.message);
      await loadModels();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const handleDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    try {
      const raw = await file.text();
      if (selectedSession) onOpenLogs();
      const res = await api.importModelManifest({
        manifest_json: raw,
        session: selectedSession || null,
        auto_sync: Boolean(selectedSession),
        install_if_missing: Boolean(selectedSession),
      });
      onNotify(`${res.model.name}: ${res.message}`);
      onGpuRefresh();
      await loadModels();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  const orbClass = (state?: string) => {
    if (state === "running") return "status-orb--ok";
    if (state === "installed") return "status-orb--busy";
    if (state === "syncing") return "status-orb--busy";
    if (state === "error") return "status-orb--err";
    return "status-orb--off";
  };

  return (
    <div
      className="aero-pane view-pane"
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => void handleDrop(e)}
      style={dragOver ? { outline: "2px dashed #1686d9", outlineOffset: -4 } : undefined}
    >
      <div className="view-topbar">
        <div className="view-topbar-group">
          <strong style={{ fontSize: 13, color: "#12426e" }}>{t("modelsTitle")}</strong>
          <label htmlFor="models-session-select" className="sr-only">
            Session
          </label>
          <select
            id="models-session-select"
            className="aero-select"
            value={selectedSession}
            disabled={!authenticated || sessions.length === 0}
            onChange={(e) => onSelectSession(e.target.value)}
          >
            {sessions.length === 0 ? (
              <option value="">{t("noActiveSessionOpt")}</option>
            ) : (
              sessions.map((s) => (
                <option key={s.endpoint} value={s.name}>
                  {s.name} ({s.hardware})
                </option>
              ))
            )}
          </select>
        </div>

        <div className="view-topbar-group">
          <button type="button" className="gel-btn gel-btn--aqua" onClick={() => setShowAdd((v) => !v)}>
            {showAdd ? t("cancel") : t("addModelBtn")}
          </button>
          <button type="button" className="gel-btn gel-btn--silver" onClick={onOpenPrompts}>
            <PromptIcon size={13} />
            <span>{t("openPromptsBtn")}</span>
          </button>
          <button
            type="button"
            className="gel-btn gel-btn--silver"
            disabled={loading}
            onClick={() => void loadModels()}
          >
            <RefreshIcon size={13} />
            <span>{t("refresh")}</span>
          </button>
        </div>
      </div>

      <div className="models-scroll">
        {showAdd && (
          <form
            onSubmit={handleCreate}
            className="bridge-panel"
            style={{ padding: 12, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 8 }}
          >
            <input
              type="text"
              className="aero-input"
              required
              placeholder={lang === "pt" ? "Nome do modelo" : "Model name"}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <select className="aero-select" value={kind} onChange={(e) => setKind(e.target.value as ModelKind)}>
              <option value="huggingface">huggingface</option>
              <option value="openai_compat">openai_compat</option>
              <option value="ollama_vm">ollama_vm</option>
              <option value="custom_script">custom_script</option>
            </select>
            <input
              type="text"
              className="aero-input"
              placeholder="Hugging Face repo (org/model)"
              value={hfRepo}
              onChange={(e) => setHfRepo(e.target.value)}
            />
            <input
              type="text"
              className="aero-input"
              placeholder={lang === "pt" ? "GPU alvo (opcional, ex: L4)" : "Target GPU (optional, e.g. L4)"}
              value={gpuTarget}
              onChange={(e) => setGpuTarget(e.target.value)}
            />
            <input
              type="number"
              className="aero-input"
              placeholder={lang === "pt" ? "VRAM requerida MiB (opcional)" : "Required VRAM MiB (optional)"}
              value={vramReq}
              onChange={(e) => setVramReq(e.target.value)}
            />
            <input
              type="number"
              className="aero-input"
              placeholder={lang === "pt" ? "Porta na VM (opcional)" : "VM port (optional)"}
              value={port}
              onChange={(e) => setPort(e.target.value)}
            />
            <input
              type="text"
              className="aero-input"
              style={{ gridColumn: "1 / -1" }}
              placeholder="install_command (opcional)"
              value={installCmd}
              onChange={(e) => setInstallCmd(e.target.value)}
            />
            <input
              type="text"
              className="aero-input"
              style={{ gridColumn: "1 / -1" }}
              placeholder="start_command (opcional)"
              value={startCmd}
              onChange={(e) => setStartCmd(e.target.value)}
            />
            <input
              type="text"
              className="aero-input"
              style={{ gridColumn: "1 / -1" }}
              placeholder={lang === "pt" ? "Descricao curta (opcional)" : "Short description (optional)"}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12 }}>
              <input
                type="checkbox"
                checked={requiresToken}
                onChange={(e) => setRequiresToken(e.target.checked)}
              />
              <span>{lang === "pt" ? "Exige Hugging Face Token" : "Requires Hugging Face Token"}</span>
            </label>
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="submit" className="gel-btn gel-btn--emerald">
                {t("save")}
              </button>
            </div>
          </form>
        )}

        {models.length === 0 ? (
          <section
            aria-label={t("emptyModelsTitle")}
            style={{
              flex: 1,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              textAlign: "center",
              padding: "24px 20px",
              gap: 12,
            }}
          >
            <img
              src="/assets/empty-gallery.png"
              alt=""
              style={{ width: 90, height: 90, objectFit: "contain", opacity: 0.92 }}
            />
            <div style={{ maxWidth: 470 }}>
              <h2 style={{ margin: "0 0 6px", fontSize: 16, color: "#0b2a46" }}>{t("emptyModelsTitle")}</h2>
              <p style={{ margin: "0 0 12px", fontSize: 13, lineHeight: 1.5, color: "var(--text-secondary)" }}>
                {t("emptyModelsBody")}
              </p>
              <div style={{ display: "flex", justifyContent: "center", gap: 8, flexWrap: "wrap" }}>
                <button type="button" className="gel-btn gel-btn--aqua" onClick={onOpenPrompts}>
                  <PromptIcon size={14} />
                  <span>{t("openPromptsBtn")}</span>
                </button>
                <button type="button" className="gel-btn gel-btn--silver" onClick={() => setShowAdd(true)}>
                  {t("addModelBtn")}
                </button>
              </div>
            </div>
          </section>
        ) : (
          <div className="models-grid">
            {models.map((item) => {
              const busy = syncingId === item.id;
              return (
                <article key={item.id} className="model-card">
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                    <span className="aero-badge">{item.kind}</span>
                    <span className="aero-badge">
                      <span className={`status-orb ${orbClass(item.sync_state)}`} />
                      {item.sync_state ?? "idle"}
                    </span>
                  </div>

                  <div>
                    <h3 style={{ margin: 0, fontSize: 14, color: "#08233a" }}>{item.name}</h3>
                    {(item.hf_repo || item.model_id) && (
                      <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 2, wordBreak: "break-all" }}>
                        HF: <code>{item.hf_repo ?? item.model_id}</code>
                      </div>
                    )}
                    <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 3 }}>
                      GPU: {item.gpu_target ?? "null"} | VRAM: {item.vram_required_mib ?? "null"} MiB
                    </div>
                  </div>

                  {(item.sync_message || item.description) && (
                    <p style={{ margin: 0, fontSize: 12, color: "var(--text-secondary)" }}>
                      {item.sync_message ?? item.description}
                    </p>
                  )}

                  <div style={{ display: "flex", flexWrap: "wrap", gap: 5, marginTop: "auto" }}>
                    <button
                      type="button"
                      className="gel-btn gel-btn--aqua"
                      style={{ minHeight: 26, padding: "2px 9px", fontSize: 11.5 }}
                      disabled={!selectedSession || busy}
                      onClick={() => void handleSync(item, true, false)}
                    >
                      {busy ? t("syncing") : t("syncAndInstall")}
                    </button>
                    <button
                      type="button"
                      className="gel-btn gel-btn--silver"
                      style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                      disabled={!selectedSession || busy}
                      onClick={() => void handleSync(item, false, false)}
                    >
                      {t("syncCheck")}
                    </button>
                    {item.start_command && (
                      <button
                        type="button"
                        className="gel-btn gel-btn--emerald"
                        style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                        disabled={!selectedSession || busy}
                        onClick={() => void handleSync(item, false, true)}
                      >
                        {t("startService")}
                      </button>
                    )}
                    <button
                      type="button"
                      className="gel-btn gel-btn--silver"
                      style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                      title={t("exportRecipe")}
                      onClick={() => void handleExport(item)}
                    >
                      <CopyIcon size={12} />
                    </button>
                    <button
                      type="button"
                      className="gel-btn gel-btn--crimson"
                      style={{ minHeight: 26, padding: "2px 8px", fontSize: 11.5 }}
                      title={t("remove")}
                      onClick={() => void handleDelete(item)}
                    >
                      <TrashIcon size={12} />
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        <div style={{ fontSize: 11.5, color: "var(--text-secondary)", paddingTop: 4 }}>{t("dropHint")}</div>
      </div>
    </div>
  );
};
