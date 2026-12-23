import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { AccountModal } from "./components/AccountModal";
import { AeroShell } from "./components/AeroShell";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { GpuGadget } from "./components/GpuGadget";
import { HfTokenModal } from "./components/HfTokenModal";
import { LiveLogsDrawer } from "./components/LiveLogsDrawer";
import { QuotaGadget } from "./components/QuotaGadget";
import { RuntimeGadget } from "./components/RuntimeGadget";
import { SessionsGadget } from "./components/SessionsGadget";
import type {
  AcceleratorName,
  ActiveTab,
  AuthStatus,
  GpuTelemetry,
  HfTokenStatus,
  SessionInfo,
  UsageData,
} from "./types/colab";
import { ModelsView } from "./views/ModelsView";
import { PromptsView } from "./views/PromptsView";
import { SessionsView } from "./views/SessionsView";

const INITIAL_AUTH: AuthStatus = {
  authenticated: false,
  email: null,
  provider: null,
  expires_in: null,
  flow_active: false,
  flow_id: null,
  auth_url: null,
  awaiting_code: false,
  demo_mode: false,
};

const INITIAL_HF: HfTokenStatus = {
  configured: false,
  masked_token: null,
  tokens_url: "https://huggingface.co/settings/tokens",
};

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>("models");
  const [auth, setAuth] = useState<AuthStatus>(INITIAL_AUTH);
  const [hfStatus, setHfStatus] = useState<HfTokenStatus>(INITIAL_HF);
  const [gpu, setGpu] = useState<GpuTelemetry | null>(null);
  const [gpuProbing, setGpuProbing] = useState(false);
  const [usage, setUsage] = useState<UsageData | null>(null);
  const [usageLoading, setUsageLoading] = useState(false);
  const [usageError, setUsageError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [selectedSession, setSelectedSession] = useState("");
  const [creatingSession, setCreatingSession] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [hfModalOpen, setHfModalOpen] = useState(false);
  const [logsOpen, setLogsOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4200);
    return () => clearTimeout(t);
  }, [toast]);

  const refreshGpu = useCallback(async () => {
    try {
      setGpu(await api.getGpuStatus());
    } catch {
      // ignore transient error
    }
  }, []);

  const syncUsageAndSessions = useCallback(async (isAuth: boolean) => {
    if (!isAuth) {
      setUsage(null);
      setUsageError(null);
      setSessions([]);
      setSelectedSession("");
      return;
    }

    setUsageLoading(true);
    try {
      const [u, sList] = await Promise.all([api.getUsage(), api.listSessions()]);
      setUsage(u);
      setUsageError(null);
      setSessions(sList);
      setSelectedSession((prev) => {
        if (prev && sList.some((s) => s.name === prev)) return prev;
        return sList[0]?.name ?? "";
      });
    } catch (err) {
      setUsageError(err instanceof Error ? err.message : String(err));
    } finally {
      setUsageLoading(false);
    }
  }, []);

  const syncAll = useCallback(async () => {
    try {
      const [a, hf, g] = await Promise.all([
        api.getAuthStatus(),
        api.getHfStatus(),
        api.getGpuStatus(),
      ]);
      setAuth(a);
      setHfStatus(hf);
      setGpu(g);
      await syncUsageAndSessions(a.authenticated);
    } catch (err) {
      showToast(err instanceof Error ? err.message : String(err));
    }
  }, [syncUsageAndSessions, showToast]);

  useEffect(() => {
    void syncAll();
  }, [syncAll]);

  useEffect(() => {
    if (!auth.authenticated) return;
    const intervalMs = sessions.length > 0 ? 15000 : 60000;
    const id = setInterval(() => {
      if (!document.hidden) {
        void syncUsageAndSessions(true);
      }
    }, intervalMs);
    return () => clearInterval(id);
  }, [auth.authenticated, sessions.length, syncUsageAndSessions]);

  const handleCreateSession = async (name: string, accelerator: AcceleratorName, highMem: boolean) => {
    setCreatingSession(true);
    try {
      const res = await api.createSession(name, accelerator, highMem);
      await syncUsageAndSessions(true);
      setSelectedSession(name);
      showToast(res.message);
    } catch (err) {
      showToast(err instanceof Error ? err.message : String(err));
    } finally {
      setCreatingSession(false);
    }
  };

  const handleStopSession = async (name: string) => {
    try {
      const res = await api.stopSession(name);
      showToast(res.message);
      await syncUsageAndSessions(true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : String(err));
    }
  };

  const handleProbeGpu = async () => {
    if (!selectedSession || gpuProbing) return;
    setGpuProbing(true);
    try {
      const next = await api.probeGpu(selectedSession);
      setGpu(next);
      if (next.message) showToast(next.message);
    } catch (err) {
      showToast(err instanceof Error ? err.message : String(err));
    } finally {
      setGpuProbing(false);
    }
  };

  const handleRestartKernel = async () => {
    if (!selectedSession) return;
    try {
      const res = await api.restartKernel(selectedSession);
      showToast(res.message);
    } catch (err) {
      showToast(err instanceof Error ? err.message : String(err));
    }
  };

  const sidebar = (
    <>
      <QuotaGadget
        authenticated={auth.authenticated}
        usage={usage}
        loading={usageLoading}
        error={usageError}
        onRefresh={() => void syncUsageAndSessions(auth.authenticated)}
        onOpenAccount={() => setAccountOpen(true)}
      />
      <GpuGadget
        selectedSession={selectedSession}
        gpu={gpu}
        probing={gpuProbing}
        onProbe={() => void handleProbeGpu()}
        onUpdated={setGpu}
        onRestartKernel={() => void handleRestartKernel()}
        onNotify={showToast}
      />
      <RuntimeGadget
        authenticated={auth.authenticated}
        creating={creatingSession}
        onCreate={handleCreateSession}
      />
      <SessionsGadget
        authenticated={auth.authenticated}
        sessions={sessions}
        selectedSession={selectedSession}
        onSelectSession={setSelectedSession}
        onRefresh={() => void syncUsageAndSessions(auth.authenticated)}
        onStopSession={(n) => void handleStopSession(n)}
      />
    </>
  );

  return (
    <ErrorBoundary>
      <AeroShell
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        auth={auth}
        hfStatus={hfStatus}
        onOpenAccount={() => setAccountOpen(true)}
        onOpenHfModal={() => setHfModalOpen(true)}
        sidebar={sidebar}
        footer={<LiveLogsDrawer open={logsOpen} onToggle={() => setLogsOpen((v) => !v)} />}
      >
        {activeTab === "models" && (
          <ModelsView
            authenticated={auth.authenticated}
            sessions={sessions}
            selectedSession={selectedSession}
            onSelectSession={setSelectedSession}
            onOpenPrompts={() => setActiveTab("prompts")}
            onOpenLogs={() => setLogsOpen(true)}
            onGpuRefresh={() => void refreshGpu()}
            onNotify={showToast}
          />
        )}
        {activeTab === "prompts" && (
          <PromptsView
            sessions={sessions}
            selectedSession={selectedSession}
            onImported={() => {
              void refreshGpu();
              setActiveTab("models");
            }}
            onOpenLogs={() => setLogsOpen(true)}
            onNotify={showToast}
          />
        )}
        {activeTab === "sessions" && (
          <SessionsView
            authenticated={auth.authenticated}
            sessions={sessions}
            selectedSession={selectedSession}
            onSelectSession={setSelectedSession}
            onRefresh={() => syncUsageAndSessions(auth.authenticated)}
            onNotify={showToast}
          />
        )}
      </AeroShell>

      <AccountModal
        open={accountOpen}
        auth={auth}
        onClose={() => setAccountOpen(false)}
        onAuthenticated={syncAll}
        onNotify={showToast}
      />

      <HfTokenModal
        open={hfModalOpen}
        status={hfStatus}
        onClose={() => setHfModalOpen(false)}
        onUpdated={setHfStatus}
        onNotify={showToast}
      />

      {toast && (
        <div className="aero-toast" role="status" aria-live="polite">
          {toast}
        </div>
      )}
    </ErrorBoundary>
  );
};

export default App;
