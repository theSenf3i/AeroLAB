import React, { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { AuthStatus } from "../types/colab";

interface AccountModalProps {
  open: boolean;
  auth: AuthStatus;
  onClose: () => void;
  onAuthenticated: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export const AccountModal: React.FC<AccountModalProps> = ({
  open,
  auth,
  onClose,
  onAuthenticated,
  onNotify,
}) => {
  const [flowId, setFlowId] = useState<string | null>(null);
  const [flowRunning, setFlowRunning] = useState(false);
  const [authUrl, setAuthUrl] = useState<string | null>(null);
  const [awaitingCode, setAwaitingCode] = useState(false);
  const [autoOpen, setAutoOpen] = useState(true);
  const [logText, setLogText] = useState("");
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const autoOpenedFlowsRef = useRef<Set<string>>(new Set());
  const codeInputRef = useRef<HTMLInputElement | null>(null);
  const modalRef = useRef<HTMLDivElement | null>(null);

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

  useEffect(() => {
    if (!flowId) return;
    const es = new EventSource(`/api/v1/auth/stream/${encodeURIComponent(flowId)}`);

    es.addEventListener("log", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data) as { text?: string };
      if (data.text) {
        setLogText((prev) => prev + data.text);
      }
    });

    es.addEventListener("url", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data) as { url?: string };
      if (data.url) {
        setAuthUrl(data.url);
        if (autoOpen && !autoOpenedFlowsRef.current.has(flowId)) {
          autoOpenedFlowsRef.current.add(flowId);
          void api.openAuthUrl(flowId, true);
        }
      }
    });

    es.addEventListener("prompt", () => {
      setAwaitingCode(true);
      setTimeout(() => codeInputRef.current?.focus(), 40);
    });

    es.addEventListener("done", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data) as { ok?: boolean };
      setFlowRunning(false);
      setAwaitingCode(false);
      es.close();
      if (data.ok) {
        onNotify("Conta Google sincronizada.");
        void onAuthenticated();
      }
    });

    es.onerror = () => {
      setFlowRunning(false);
      es.close();
    };

    return () => {
      es.close();
    };
  }, [flowId, autoOpen, onAuthenticated, onNotify]);

  if (!open) return null;

  const startFlow = async (logoutFirst: boolean) => {
    setLogText("");
    setAuthUrl(null);
    setAwaitingCode(false);
    setCode("");
    setFlowRunning(true);
    try {
      const res = await api.startAuthSwitch(logoutFirst);
      setFlowId(res.flow_id);
    } catch (err) {
      setFlowRunning(false);
      setLogText(`[erro] ${err instanceof Error ? err.message : String(err)}\n`);
    }
  };

  const handleSubmitCode = async (overrideCode?: string) => {
    const val = (overrideCode ?? code).trim();
    if (!flowId || !val || submitting) return;
    setSubmitting(true);
    try {
      await api.submitAuthCode(flowId, val);
      setCode("");
      setAwaitingCode(false);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handlePasteAndSend = async () => {
    try {
      const clip = (await navigator.clipboard.readText()).trim();
      if (!clip) {
        onNotify("Area de transferencia vazia.");
        return;
      }
      setCode(clip);
      await handleSubmitCode(clip);
    } catch {
      onNotify("Cole o codigo manualmente no campo abaixo.");
      codeInputRef.current?.focus();
    }
  };

  const handleLogoutOnly = async () => {
    try {
      await api.logout();
      onNotify("Conta local desconectada.");
      await onAuthenticated();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div
      className="aero-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="account-modal-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="aero-modal" ref={modalRef}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
          <div>
            <h2 id="account-modal-title" style={{ margin: 0, fontSize: 16 }}>
              Conta Google Colab
            </h2>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
              {auth.authenticated
                ? `Conectado como ${auth.email ?? "conta ativa"} (${auth.provider ?? "oauth2"}, expira em ${auth.expires_in ?? "?"})`
                : "Nenhuma conta conectada no momento."}
            </div>
          </div>
          <button type="button" className="gel-btn gel-btn--silver" onClick={onClose}>
            Fechar
          </button>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <button
            type="button"
            className="gel-btn gel-btn--aqua"
            disabled={flowRunning}
            onClick={() => void startFlow(auth.authenticated)}
          >
            {auth.authenticated ? "Trocar de Conta" : "Conectar Conta"}
          </button>
          {auth.authenticated && (
            <button
              type="button"
              className="gel-btn gel-btn--crimson"
              disabled={flowRunning}
              onClick={() => void handleLogoutOnly()}
            >
              Sair da Conta
            </button>
          )}
          {flowRunning && (
            <button
              type="button"
              className="gel-btn gel-btn--silver"
              onClick={() => void api.cancelAuth()}
            >
              Cancelar Fluxo
            </button>
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 8 }}>
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={autoOpen}
              onChange={(e) => setAutoOpen(e.target.checked)}
            />
            <span>Abrir link no navegador automaticamente (max 1 aba)</span>
          </label>

          <button
            type="button"
            className="gel-btn gel-btn--silver"
            disabled={!flowId || !authUrl}
            onClick={() => flowId && void api.openAuthUrl(flowId, false)}
          >
            Abrir Link no Navegador
          </button>
        </div>

        <pre
          className="chat-pre"
          style={{ height: 180, overflowY: "auto", margin: "0 0 10px 0", fontSize: 11.5 }}
        >
          {logText || "Clique em Conectar / Trocar de Conta para iniciar o fluxo OAuth oficial do Google."}
        </pre>

        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <label htmlFor="oauth-code-input" className="sr-only">
            Codigo de autorizacao
          </label>
          <input
            ref={codeInputRef}
            id="oauth-code-input"
            type="text"
            className="aero-input"
            style={{ flex: 1, fontFamily: "var(--font-mono)" }}
            disabled={!awaitingCode || submitting}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                void handleSubmitCode();
              }
            }}
            placeholder={
              awaitingCode
                ? "Cole o codigo retornado pelo Google..."
                : "Aguardando solicitacao de codigo..."
            }
          />
          <button
            type="button"
            className="gel-btn gel-btn--aqua"
            disabled={!awaitingCode || submitting}
            onClick={() => void handlePasteAndSend()}
          >
            Colar e Enviar
          </button>
          <button
            type="button"
            className="gel-btn gel-btn--emerald"
            disabled={!awaitingCode || submitting || !code.trim()}
            onClick={() => void handleSubmitCode()}
          >
            Enviar
          </button>
        </div>
      </div>
    </div>
  );
};
