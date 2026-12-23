import type {
  AcceleratorName,
  AuthStatus,
  GpuTelemetry,
  HfTokenStatus,
  LogEntry,
  ModelKind,
  ModelManifest,
  ModelSyncResponse,
  RemoteFileItem,
  SessionInfo,
  UsageData,
} from "../types/colab";

async function apiJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: unknown; message?: string };
      if (typeof data.detail === "string") {
        msg = data.detail;
      } else if (data.detail && typeof data.detail === "object" && "message" in data.detail) {
        msg = String((data.detail as { message: unknown }).message);
      } else if (data.message) {
        msg = data.message;
      }
    } catch {
      // keep fallback HTTP message
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const api = {
  getAuthStatus: () => apiJson<AuthStatus>("/api/v1/auth/status"),
  startAuthSwitch: (logoutFirst: boolean) =>
    apiJson<{ flow_id: string }>("/api/v1/auth/start-switch", {
      method: "POST",
      body: JSON.stringify({ logout_first: logoutFirst }),
    }),
  openAuthUrl: (flowId: string, auto: boolean) =>
    apiJson<{ opened: boolean; reason: string | null }>("/api/v1/auth/open-url", {
      method: "POST",
      body: JSON.stringify({ flow_id: flowId, auto }),
    }),
  submitAuthCode: (flowId: string, code: string) =>
    apiJson<{ ok: boolean; message: string }>("/api/v1/auth/submit-code", {
      method: "POST",
      body: JSON.stringify({ flow_id: flowId, code }),
    }),
  cancelAuth: () => apiJson<{ ok: boolean; message: string }>("/api/v1/auth/cancel", { method: "POST" }),
  logout: () => apiJson<{ ok: boolean; message: string }>("/api/v1/auth/logout", { method: "POST" }),

  getUsage: () => apiJson<UsageData>("/api/v1/usage"),

  listSessions: () => apiJson<SessionInfo[]>("/api/v1/sessions"),
  createSession: (name: string, accelerator: AcceleratorName, highMem: boolean) =>
    apiJson<{ ok: boolean; message: string }>("/api/v1/sessions", {
      method: "POST",
      body: JSON.stringify({ name, accelerator, high_mem: highMem }),
    }),
  restartKernel: (name: string) =>
    apiJson<{ ok: boolean; message: string }>(`/api/v1/sessions/${encodeURIComponent(name)}/restart`, {
      method: "POST",
    }),
  openSessionWeb: (name: string) =>
    apiJson<{ ok: boolean; message: string; url: string | null }>(
      `/api/v1/sessions/${encodeURIComponent(name)}/open-web`,
      { method: "POST" },
    ),
  stopSession: (name: string) =>
    apiJson<{ ok: boolean; message: string }>(`/api/v1/sessions/${encodeURIComponent(name)}`, {
      method: "DELETE",
    }),
  stopAllSessions: () =>
    apiJson<{ ok: boolean; message: string }>("/api/v1/sessions/all", { method: "DELETE" }),

  listModels: () => apiJson<ModelManifest[]>("/api/v1/models"),
  createModelPreset: (payload: {
    name: string;
    kind: ModelKind;
    model_id?: string;
    hf_repo?: string;
    requires_hf_token?: boolean;
    gpu_target?: string | null;
    vram_required_mib?: number | null;
    install_command?: string;
    start_command?: string;
    port?: number | null;
    health_url?: string;
    check_path?: string;
    description?: string;
  }) =>
    apiJson<ModelManifest>("/api/v1/models", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  importModelManifest: (payload: {
    manifest_json: string;
    session?: string | null;
    auto_sync: boolean;
    install_if_missing: boolean;
  }) =>
    apiJson<ModelSyncResponse>("/api/v1/models/import", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  exportModelManifest: (id: string) =>
    apiJson<Record<string, unknown>>(`/api/v1/models/${encodeURIComponent(id)}/export`),
  syncModel: (
    id: string,
    payload: { session: string; install_if_missing: boolean; start_after_install: boolean },
  ) =>
    apiJson<ModelSyncResponse>(`/api/v1/models/${encodeURIComponent(id)}/sync`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteModelPreset: (id: string) =>
    apiJson<{ ok: boolean; message: string }>(`/api/v1/models/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),

  getHfStatus: () => apiJson<HfTokenStatus>("/api/v1/settings/huggingface"),
  setHfToken: (token: string) =>
    apiJson<HfTokenStatus>("/api/v1/settings/huggingface", {
      method: "PUT",
      body: JSON.stringify({ token }),
    }),
  clearHfToken: () => apiJson<HfTokenStatus>("/api/v1/settings/huggingface", { method: "DELETE" }),
  openHfPortal: () =>
    apiJson<{ ok: boolean; message: string; url: string | null }>(
      "/api/v1/settings/huggingface/open-portal",
      { method: "POST" },
    ),

  getGpuStatus: () => apiJson<GpuTelemetry>("/api/v1/gpu"),
  configureGpu: (payload: {
    gpu_name?: string | null;
    vram_total_mib?: number | null;
    vram_required_mib?: number | null;
  }) =>
    apiJson<GpuTelemetry>("/api/v1/gpu/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  probeGpu: (session: string) =>
    apiJson<GpuTelemetry>(`/api/v1/gpu/probe?session=${encodeURIComponent(session)}`, {
      method: "POST",
    }),
  resetGpu: () => apiJson<GpuTelemetry>("/api/v1/gpu", { method: "DELETE" }),

  listLogs: () => apiJson<LogEntry[]>("/api/v1/logs"),
  clearLogs: () => apiJson<{ ok: boolean; message: string }>("/api/v1/logs/clear", { method: "POST" }),

  listRemoteFiles: (session: string, path: string) =>
    apiJson<RemoteFileItem[]>(
      `/api/v1/images/files?session=${encodeURIComponent(session)}&path=${encodeURIComponent(path)}`,
    ),
  uploadRemoteFile: (session: string, remoteDir: string, file: File) => {
    const fd = new FormData();
    fd.append("session", session);
    fd.append("remote_dir", remoteDir);
    fd.append("file", file);
    return apiJson<{ ok: boolean; message: string }>("/api/v1/images/upload", {
      method: "POST",
      body: fd,
    });
  },
  deleteRemoteFile: (session: string, remotePath: string) =>
    apiJson<{ ok: boolean; message: string }>(
      `/api/v1/images/remote?session=${encodeURIComponent(session)}&remote_path=${encodeURIComponent(remotePath)}`,
      { method: "DELETE" },
    ),
  getRemoteFileUrl: (session: string, remotePath: string, download = false) =>
    `/api/v1/images/download?session=${encodeURIComponent(session)}&remote_path=${encodeURIComponent(remotePath)}&download=${download ? "true" : "false"}`,
};
