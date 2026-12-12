import React, { createContext, useContext, useEffect, useState } from "react";

export type Lang = "pt" | "en";

const STORAGE_KEY = "aerolab.lang";

interface I18nContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: TranslationKey) => string;
}

const MESSAGES = {
  pt: {
    brandSub: "Hub Google Colab & Modelos Hugging Face",
    tabModels: "Modelos de IA",
    tabPrompts: "Prompts",
    tabSessions: "Sessoes & Arquivos",
    demoBadge: "MODO DEMO",
    hfBtnConfigured: "HF Token: OK",
    hfBtnMissing: "Token Hugging Face",
    connectAccount: "Conectar Conta",
    connectedAccount: "Conta conectada",
    computeUnits: "Compute Units",
    connectQuotaHint: "Conecte sua conta para sincronizar as moedas do Colab automaticamente.",
    syncNow: "Sincronizar saldo agora",
    syncing: "Sincronizando...",
    waitingData: "Aguardando dados",
    rateLabel: "Taxa",
    noActiveBurn: "Sem consumo ativo",
    estimate: "Estimativa",
    assignments: "Atribuicoes",
    activeSuffix: "ativa(s)",
    syncedPeak: "Pico sincronizado",
    updatedAt: "Atualizado",
    hardwareRuntime: "Hardware / Runtime",
    sessionPlaceholder: "Nome da sessao (ex: colab-l4)",
    allocatingVm: "Alocando VM...",
    startSession: "Iniciar Sessao",
    activeSessions: "Sessoes Ativas",
    noRunningVm: "Nenhuma VM rodando no momento.",
    connectSeeVms: "Conecte sua conta para ver suas VMs.",
    stop: "Parar",
    gpuMonitor: "Monitor GPU / VRAM",
    gpuUnconfigured: "Nao configurada (valores nulos)",
    gpuDetectBtn: "Detectar (nvidia-smi)",
    gpuProbing: "Detectando...",
    gpuConfigBtn: "Configurar",
    gpuResetBtn: "Limpar",
    gpuRestartKernel: "Reiniciar Kernel",
    gpuNameLabel: "GPU",
    gpuVramLabel: "VRAM",
    gpuTargetReq: "Requisito do modelo",
    gpuManualTitle: "Configurar GPU / VRAM manualmente",
    gpuNamePlaceholder: "Ex: T4, L4, A100",
    gpuTotalPlaceholder: "VRAM total (MiB)",
    gpuReqPlaceholder: "VRAM requerida (MiB)",
    save: "Salvar",
    cancel: "Cancelar",
    close: "Fechar",
    modelsTitle: "Modelos de IA (Aberto / Hugging Face)",
    noActiveSessionOpt: "Sem sessao ativa",
    refresh: "Atualizar",
    addModelBtn: "Adicionar Modelo",
    importJsonBtn: "Importar JSON",
    openPromptsBtn: "Ir para Prompts",
    emptyModelsTitle: "Nenhum modelo configurado",
    emptyModelsBody:
      "O AeroLAB inicia limpo, sem modelos pre-instalados. Cole um manifesto .colab-model.json, arraste um arquivo para ca ou gere um pronto na aba Prompts.",
    syncAndInstall: "Baixar / Sincronizar",
    syncCheck: "Verificar VM",
    startService: "Iniciar",
    exportRecipe: "Exportar JSON",
    remove: "Remover",
    dropHint: "Dica: voce pode arrastar arquivos .colab-model.json aqui ou editar a pasta models/ no disco (auto-sync ativo).",
    promptsTitle: "Prompts & Importacao Rapida",
    promptsSubtitle:
      "Copie um prompt pronto para qualquer IA pesquisar no Hugging Face, preencher o JSON do modelo e sincronizar automaticamente com seu Colab.",
    copyPrompt: "Copiar Prompt",
    pasteImportTitle: "Colar JSON gerado ou enviar arquivo .colab-model.json",
    autoSyncCheck: "Baixar do Hugging Face e sincronizar automaticamente na sessao selecionada",
    importAndSync: "Importar e Sincronizar",
    importOnly: "Importar Manifesto",
    uploadJsonFile: "Abrir arquivo .json",
    hfModalTitle: "Token do Hugging Face",
    hfModalDesc:
      "Salvo apenas localmente na pasta data/ desta maquina (nunca enviado para repositorios). Necessario para baixar modelos privados/gated ou acelerar downloads do Hugging Face.",
    hfOpenPortal: "Abrir pagina de Tokens no Hugging Face",
    hfInputPlaceholder: "Cole seu token hf_...",
    hfSaveToken: "Salvar Token Localmente",
    hfRemoveToken: "Remover Token",
    hfStatusConfigured: "Token salvo localmente",
    hfStatusMissing: "Nenhum token configurado",
    liveLogsTitle: "Console de Logs ao Vivo",
    clearLogs: "Limpar",
    showLogs: "Mostrar Logs",
    hideLogs: "Ocultar Logs",
    noLogsYet: "Nenhum log registrado ainda. Sincronizacoes e downloads do Hugging Face aparecem aqui em tempo real.",
    sessionsTitle: "Sessoes & Runtime Remoto",
    stopAll: "Parar Todas",
    confirmStopAll: "Confirmar: Parar Todas",
    selectSession: "Selecionar Sessao",
    colabWeb: "Colab Web",
    restart: "Reiniciar",
    exportIpynb: "Exportar .ipynb",
    vmFiles: "Arquivos da VM",
    back: "Voltar",
    folderUp: "Pasta Acima",
    reload: "Recarregar",
    uploadFile: "Enviar Arquivo",
  },
  en: {
    brandSub: "Google Colab & Hugging Face Model Hub",
    tabModels: "AI Models",
    tabPrompts: "Prompts",
    tabSessions: "Sessions & Files",
    demoBadge: "DEMO MODE",
    hfBtnConfigured: "HF Token: OK",
    hfBtnMissing: "Hugging Face Token",
    connectAccount: "Connect Account",
    connectedAccount: "Connected",
    computeUnits: "Compute Units",
    connectQuotaHint: "Connect your Google account to sync Colab Compute Units automatically.",
    syncNow: "Sync balance now",
    syncing: "Syncing...",
    waitingData: "Waiting for data",
    rateLabel: "Rate",
    noActiveBurn: "No active burn",
    estimate: "Estimate",
    assignments: "Assignments",
    activeSuffix: "active",
    syncedPeak: "Synced peak",
    updatedAt: "Updated",
    hardwareRuntime: "Hardware / Runtime",
    sessionPlaceholder: "Session name (e.g. colab-l4)",
    allocatingVm: "Allocating VM...",
    startSession: "Start Session",
    activeSessions: "Active Sessions",
    noRunningVm: "No running VM right now.",
    connectSeeVms: "Connect your account to list your VMs.",
    stop: "Stop",
    gpuMonitor: "GPU / VRAM Monitor",
    gpuUnconfigured: "Not configured (null values)",
    gpuDetectBtn: "Detect (nvidia-smi)",
    gpuProbing: "Detecting...",
    gpuConfigBtn: "Configure",
    gpuResetBtn: "Reset",
    gpuRestartKernel: "Restart Kernel",
    gpuNameLabel: "GPU",
    gpuVramLabel: "VRAM",
    gpuTargetReq: "Model requirement",
    gpuManualTitle: "Configure GPU / VRAM manually",
    gpuNamePlaceholder: "e.g. T4, L4, A100",
    gpuTotalPlaceholder: "Total VRAM (MiB)",
    gpuReqPlaceholder: "Required VRAM (MiB)",
    save: "Save",
    cancel: "Cancel",
    close: "Close",
    modelsTitle: "AI Models (Open / Hugging Face)",
    noActiveSessionOpt: "No active session",
    refresh: "Refresh",
    addModelBtn: "Add Model",
    importJsonBtn: "Import JSON",
    openPromptsBtn: "Open Prompts",
    emptyModelsTitle: "No models configured",
    emptyModelsBody:
      "AeroLAB starts clean with zero pre-installed models. Paste a .colab-model.json manifest, drop a file here, or generate one in the Prompts tab.",
    syncAndInstall: "Download / Sync",
    syncCheck: "Check VM",
    startService: "Start",
    exportRecipe: "Export JSON",
    remove: "Remove",
    dropHint: "Tip: drag .colab-model.json files here or edit the models/ folder on disk (live auto-sync enabled).",
    promptsTitle: "Prompts & Quick Import",
    promptsSubtitle:
      "Copy a ready-to-use prompt so any AI finds a Hugging Face model, fills the JSON manifest fields, and syncs directly with your Colab VM.",
    copyPrompt: "Copy Prompt",
    pasteImportTitle: "Paste generated JSON or load a .colab-model.json file",
    autoSyncCheck: "Download from Hugging Face and auto-sync on the active session",
    importAndSync: "Import & Sync",
    importOnly: "Import Manifest",
    uploadJsonFile: "Open .json file",
    hfModalTitle: "Hugging Face Token",
    hfModalDesc:
      "Stored strictly locally in data/ on your machine (never committed). Required for gated models or faster Hugging Face downloads.",
    hfOpenPortal: "Open Hugging Face Tokens Page",
    hfInputPlaceholder: "Paste your hf_... token",
    hfSaveToken: "Save Token Locally",
    hfRemoveToken: "Remove Token",
    hfStatusConfigured: "Token saved locally",
    hfStatusMissing: "No token configured",
    liveLogsTitle: "Live Logs Console",
    clearLogs: "Clear",
    showLogs: "Show Logs",
    hideLogs: "Hide Logs",
    noLogsYet: "No logs yet. Hugging Face downloads and VM sync output stream here in real time.",
    sessionsTitle: "Sessions & Remote Runtime",
    stopAll: "Stop All",
    confirmStopAll: "Confirm: Stop All",
    selectSession: "Select Session",
    colabWeb: "Colab Web",
    restart: "Restart",
    exportIpynb: "Export .ipynb",
    vmFiles: "VM Files",
    back: "Back",
    folderUp: "Up",
    reload: "Reload",
    uploadFile: "Upload File",
  },
} as const;

export type TranslationKey = keyof typeof MESSAGES.pt;

const I18nContext = createContext<I18nContextValue>({
  lang: "pt",
  setLang: () => {},
  t: (k) => MESSAGES.pt[k],
});

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<Lang>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "pt" || saved === "en") return saved;
    } catch {
      // ignore storage failure
    }
    return "pt";
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      // ignore storage failure
    }
  }, [lang]);

  const setLang = (next: Lang) => setLangState(next);
  const t = (key: TranslationKey): string => MESSAGES[lang][key];

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
};

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}
