export type AcceleratorName =
  | "CPU"
  | "T4"
  | "L4"
  | "G4"
  | "A100"
  | "H100"
  | "V5E1"
  | "V6E1";

export type ModelKind = "huggingface" | "ollama_vm" | "openai_compat" | "custom_script";
export type ModelState = "unconfigured" | "idle" | "syncing" | "installed" | "running" | "error";

export type ActiveTab = "models" | "prompts" | "sessions";

export interface AuthStatus {
  authenticated: boolean;
  email: string | null;
  provider: string | null;
  expires_in: string | null;
  flow_active: boolean;
  flow_id: string | null;
  auth_url: string | null;
  awaiting_code: boolean;
  demo_mode?: boolean;
}

export interface UsagePoint {
  timestamp: string;
  balance: number;
  rate_hourly: number;
}

export interface UsageData {
  balance: number;
  rate_hourly: number;
  assignments_count: number;
  estimated_hours_remaining: number | null;
  peak_balance: number;
  fill_percent: number;
  synced_at: string;
  history: UsagePoint[];
}

export interface SessionInfo {
  name: string;
  endpoint: string;
  hardware: string;
  shape: string;
  variant: string;
  status: string;
  last_execution: string | null;
  is_orphan: boolean;
}

export interface ModelManifest {
  schema_version?: string;
  id: string;
  name: string;
  kind: ModelKind;
  model_id: string | null;
  hf_repo?: string | null;
  hf_files?: string[];
  requires_hf_token?: boolean;
  gpu_target?: string | null;
  vram_required_mib?: number | null;
  remote_dir?: string;
  install_command?: string | null;
  start_command?: string | null;
  script_template: string | null;
  port?: number | null;
  health_url?: string | null;
  check_path?: string | null;
  description: string;
  tags?: string[];
  builtin: boolean;
  sync_state?: ModelState;
  sync_message?: string | null;
  last_synced_at?: string | null;
}

export interface ModelSyncResponse {
  model: ModelManifest;
  ok: boolean;
  message: string;
}

export interface HfTokenStatus {
  configured: boolean;
  masked_token: string | null;
  tokens_url: string;
}

export interface GpuTelemetry {
  configured: boolean;
  source: "unconfigured" | "manual" | "manifest" | "nvidia-smi";
  gpu_name: string | null;
  vram_total_mib: number | null;
  vram_used_mib: number | null;
  vram_free_mib: number | null;
  temp_c: number | null;
  util_pct: number | null;
  vram_required_mib: number | null;
  session: string | null;
  updated_at: string | null;
  message: string | null;
}

export interface LogEntry {
  timestamp: string;
  source: string;
  level: string;
  message: string;
}

export interface RemoteFileItem {
  name: string;
  path: string;
  is_dir: boolean;
  is_image: boolean;
  is_video: boolean;
}
