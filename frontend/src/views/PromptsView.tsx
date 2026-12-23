import React, { useRef, useState } from "react";
import { api } from "../api/client";
import { CopyIcon } from "../components/AeroIcons";
import { useI18n, type Lang } from "../i18n/translations";
import type { SessionInfo } from "../types/colab";

interface PromptsViewProps {
  sessions: SessionInfo[];
  selectedSession: string;
  onImported: () => void;
  onOpenLogs: () => void;
  onNotify: (msg: string) => void;
}

type PromptKind = "add_model" | "find_by_gpu";

const IMPLICIT_SCHEMA = `{
  "schema_version": "1.0",
  "id": "model-slug",
  "name": "Model Name",
  "kind": "huggingface",
  "hf_repo": "org/model-repo-id",
  "hf_files": [],
  "requires_hf_token": false,
  "gpu_target": "L4",
  "vram_required_mib": 12000,
  "remote_dir": "/content/models",
  "check_path": "/content/models/model-slug",
  "install_command": "pip install -q huggingface_hub",
  "start_command": null,
  "port": null,
  "health_url": null,
  "description": "Resumo curto do modelo"
}`;

function buildPromptText(lang: Lang, kind: PromptKind): string {
  if (kind === "add_model") {
    if (lang === "pt") {
      return [
        "Quero adicionar o modelo [coloque o nome do modelo aqui] no AeroLAB usando o Hugging Face.",
        "",
        "Pesquise o repositorio oficial no Hugging Face (hf_repo), verifique se exige token (requires_hf_token) e estime a GPU alvo (gpu_target) e VRAM necessaria em MiB (vram_required_mib).",
        "Responda APENAS com o bloco JSON abaixo preenchido para eu colar direto no AeroLAB:",
        "",
        IMPLICIT_SCHEMA,
      ].join("\n");
    }
    return [
      "I want to add the model [put the model name here] to AeroLAB using Hugging Face.",
      "",
      "Look up the official Hugging Face repository (hf_repo), check if it requires a token (requires_hf_token), and estimate the target GPU (gpu_target) and required VRAM in MiB (vram_required_mib).",
      "Reply ONLY with the filled JSON block below so I can paste it directly into AeroLAB:",
      "",
      IMPLICIT_SCHEMA,
    ].join("\n");
  }

  if (lang === "pt") {
    return [
      "Faca uma lista com os 3 melhores modelos de IA no Hugging Face para [coloque aqui o que voce quer usar] considerando que vou rodar na placa de video [coloque aqui a placa de video, ex: T4, L4, A100].",
      "",
      "Para cada um dos 3 modelos, informe: nome, tamanho, VRAM estimada e por que vale a pena nessa GPU.",
      "Em seguida, gere o bloco JSON abaixo preenchido para o modelo #1 da lista (ou o que eu escolher) para eu colar direto no AeroLAB:",
      "",
      IMPLICIT_SCHEMA,
    ].join("\n");
  }

  return [
    "Make a list of the 3 best AI models on Hugging Face for [put what you want to use here] considering I will run it on [put your GPU here, e.g. T4, L4, A100].",
    "",
    "For each of the 3 models, include: name, size, estimated VRAM, and why it fits this GPU.",
    "Then output the filled JSON block below for the #1 pick (or whichever one I choose) so I can paste it directly into AeroLAB:",
    "",
    IMPLICIT_SCHEMA,
  ].join("\n");
}

export const PromptsView: React.FC<PromptsViewProps> = ({
  sessions,
  selectedSession,
  onImported,
  onOpenLogs,
  onNotify,
}) => {
  const { lang, t } = useI18n();
  const [promptKind, setPromptKind] = useState<PromptKind>("add_model");
  const [jsonText, setJsonText] = useState("");
  const [autoSync, setAutoSync] = useState(false);
  const [importing, setImporting] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const promptText = buildPromptText(lang, promptKind);

  const handleCopyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(promptText);
      onNotify(lang === "pt" ? "Prompt copiado para a area de transferencia." : "Prompt copied to clipboard.");
    } catch {
      onNotify(lang === "pt" ? "Falha ao copiar para a area de transferencia." : "Failed to access clipboard.");
    }
  };

  const handleFilePick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setJsonText(text);
    e.target.value = "";
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!jsonText.trim() || importing) return;
    setImporting(true);
    const shouldInstall = Boolean(autoSync && selectedSession);
    if (shouldInstall) {
      onOpenLogs();
    }
    try {
      const res = await api.importModelManifest({
        manifest_json: jsonText,
        session: selectedSession || null,
        auto_sync: shouldInstall,
        install_if_missing: shouldInstall,
      });
      onNotify(`${res.model.name}: ${res.message}`);
      setJsonText("");
      onImported();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="aero-pane view-pane">
      <div className="view-topbar">
        <div>
          <strong style={{ fontSize: 13, color: "#12426e" }}>{t("promptsTitle")}</strong>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 2 }}>
            {t("promptsSubtitle")}
          </div>
        </div>
        <span className="aero-badge">
          {selectedSession || (sessions[0]?.name ?? t("noActiveSessionOpt"))}
        </span>
      </div>

      <div className="models-scroll">
        <section className="bridge-panel" aria-label="Prompt templates">
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              padding: "9px 12px",
              background: "#eaf4fc",
              borderBottom: "1px solid #c2daeb",
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              <button
                type="button"
                className={`gel-btn ${promptKind === "add_model" ? "gel-btn--aqua" : "gel-btn--silver"}`}
                style={{ minHeight: 28, padding: "3px 10px", fontSize: 12 }}
                onClick={() => setPromptKind("add_model")}
              >
                {lang === "pt" ? "Adicionar Modelo (Hugging Face)" : "Add Model (Hugging Face)"}
              </button>
              <button
                type="button"
                className={`gel-btn ${promptKind === "find_by_gpu" ? "gel-btn--aqua" : "gel-btn--silver"}`}
                style={{ minHeight: 28, padding: "3px 10px", fontSize: 12 }}
                onClick={() => setPromptKind("find_by_gpu")}
              >
                {lang === "pt" ? "Top 3 Modelos por GPU" : "Top 3 Models by GPU"}
              </button>
            </div>

            <button
              type="button"
              className="gel-btn gel-btn--aqua"
              style={{ minHeight: 28, padding: "3px 10px", fontSize: 12 }}
              onClick={() => void handleCopyPrompt()}
            >
              <CopyIcon size={13} />
              <span>{t("copyPrompt")}</span>
            </button>
          </div>

          <div style={{ padding: 12 }}>
            <pre className="chat-pre" style={{ margin: 0, maxHeight: 230, overflowY: "auto" }}>
              {promptText}
            </pre>
          </div>
        </section>

        <section className="bridge-panel" aria-label={t("pasteImportTitle")}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              padding: "9px 12px",
              background: "#eaf4fc",
              borderBottom: "1px solid #c2daeb",
            }}
          >
            <strong style={{ fontSize: 12.5, color: "#12426e" }}>{t("pasteImportTitle")}</strong>
            <div>
              <input
                ref={fileRef}
                type="file"
                accept=".json,.colab-model.json"
                style={{ display: "none" }}
                onChange={(e) => void handleFilePick(e)}
              />
              <button
                type="button"
                className="gel-btn gel-btn--silver"
                style={{ minHeight: 26, padding: "2px 10px", fontSize: 11.5 }}
                onClick={() => fileRef.current?.click()}
              >
                {t("uploadJsonFile")}
              </button>
            </div>
          </div>

          <form onSubmit={handleImport} style={{ padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
            <label htmlFor="prompt-json-import" className="sr-only">
              {t("pasteImportTitle")}
            </label>
            <textarea
              id="prompt-json-import"
              className="aero-textarea"
              rows={6}
              style={{ fontFamily: "var(--font-mono)", fontSize: 12 }}
              placeholder={
                lang === "pt"
                  ? "Cole aqui a resposta da IA (o AeroLAB le o bloco automaticamente)..."
                  : "Paste the AI response here (AeroLAB reads the block automatically)..."
              }
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
            />

            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
              <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={autoSync}
                  disabled={!selectedSession}
                  onChange={(e) => setAutoSync(e.target.checked)}
                />
                <span>
                  {t("autoSyncCheck")}
                  {selectedSession ? ` (${selectedSession})` : ""}
                </span>
              </label>

              <button
                type="submit"
                className="gel-btn gel-btn--emerald"
                disabled={importing || !jsonText.trim()}
              >
                {importing ? t("syncing") : autoSync && selectedSession ? t("importAndSync") : t("importOnly")}
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
};
