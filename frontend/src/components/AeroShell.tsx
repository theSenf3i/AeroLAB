import React from "react";
import { useI18n } from "../i18n/translations";
import type { ActiveTab, AuthStatus, HfTokenStatus } from "../types/colab";
import { KeyIcon, ModelsIcon, PromptIcon, ServerIcon } from "./AeroIcons";

interface AeroShellProps {
  activeTab: ActiveTab;
  onSelectTab: (tab: ActiveTab) => void;
  auth: AuthStatus;
  hfStatus: HfTokenStatus;
  onOpenAccount: () => void;
  onOpenHfModal: () => void;
  sidebar: React.ReactNode;
  footer?: React.ReactNode;
  children: React.ReactNode;
}

export const AeroShell: React.FC<AeroShellProps> = ({
  activeTab,
  onSelectTab,
  auth,
  hfStatus,
  onOpenAccount,
  onOpenHfModal,
  sidebar,
  footer,
  children,
}) => {
  const { lang, setLang, t } = useI18n();

  const tabs: { id: ActiveTab; label: string; icon: React.ReactNode }[] = [
    { id: "models", label: t("tabModels"), icon: <ModelsIcon size={16} /> },
    { id: "prompts", label: t("tabPrompts"), icon: <PromptIcon size={16} /> },
    { id: "sessions", label: t("tabSessions"), icon: <ServerIcon size={16} /> },
  ];

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      onSelectTab(tabs[(idx + 1) % tabs.length].id);
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      onSelectTab(tabs[(idx - 1 + tabs.length) % tabs.length].id);
    }
  };

  return (
    <div className="aero-desktop">
      <div className="aero-window">
        <header className="aero-titlebar">
          <div className="brand-lockup">
            <img src="/assets/app-emblem.png" alt="AeroLAB" className="brand-emblem" />
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <h1 className="brand-title">AeroLAB</h1>
                {auth.demo_mode && (
                  <span className="aero-badge" style={{ borderColor: "#d97706", color: "#92400e", background: "#fef3c7" }}>
                    {t("demoBadge")}
                  </span>
                )}
              </div>
              <div className="brand-sub">{t("brandSub")}</div>
            </div>
          </div>

          <nav className="aero-tablist" role="tablist" aria-label="App sections">
            {tabs.map((tab, idx) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                id={`tab-${tab.id}`}
                aria-selected={activeTab === tab.id}
                aria-controls={`panel-${tab.id}`}
                tabIndex={activeTab === tab.id ? 0 : -1}
                className="aero-tab"
                onClick={() => onSelectTab(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            ))}
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
            <div className="lang-switch" role="group" aria-label="Language switcher">
              <button
                type="button"
                className={`lang-switch__btn ${lang === "pt" ? "is-active" : ""}`}
                onClick={() => setLang("pt")}
                aria-pressed={lang === "pt"}
              >
                PT
              </button>
              <button
                type="button"
                className={`lang-switch__btn ${lang === "en" ? "is-active" : ""}`}
                onClick={() => setLang("en")}
                aria-pressed={lang === "en"}
              >
                EN
              </button>
            </div>

            <button
              type="button"
              className="gel-btn gel-btn--silver gel-btn--pill"
              onClick={onOpenHfModal}
              aria-label={t("hfModalTitle")}
              style={{ minHeight: 30, padding: "4px 10px", fontSize: 12 }}
            >
              <span className={`status-orb ${hfStatus.configured ? "status-orb--ok" : "status-orb--off"}`} />
              <KeyIcon size={13} />
              <span>{hfStatus.configured ? t("hfBtnConfigured") : t("hfBtnMissing")}</span>
            </button>

            <button
              type="button"
              className={`gel-btn gel-btn--pill ${auth.authenticated ? "gel-btn--silver" : "gel-btn--aqua"}`}
              onClick={onOpenAccount}
              aria-label={t("connectAccount")}
              style={{ minHeight: 30, padding: "4px 12px", fontSize: 12 }}
            >
              <span className={`status-orb ${auth.authenticated ? "status-orb--ok" : "status-orb--off"}`} />
              <span>{auth.authenticated ? auth.email ?? t("connectedAccount") : t("connectAccount")}</span>
            </button>
          </div>
        </header>

        <div className="aero-workspace">
          <aside className="aero-sidebar" aria-label="Telemetry and hardware gadgets">
            {sidebar}
          </aside>
          <main
            className="aero-main"
            id={`panel-${activeTab}`}
            role="tabpanel"
            aria-labelledby={`tab-${activeTab}`}
          >
            {children}
          </main>
        </div>

        {footer}
      </div>
    </div>
  );
};
