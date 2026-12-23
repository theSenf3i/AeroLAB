import React, { useState } from "react";
import { useI18n } from "../i18n/translations";
import type { AcceleratorName } from "../types/colab";

const ACCELERATORS: AcceleratorName[] = ["CPU", "T4", "L4", "G4", "A100", "H100", "V5E1", "V6E1"];
const SINGLE_SHAPE = new Set<AcceleratorName>(["L4", "V5E1", "V6E1"]);

interface RuntimeGadgetProps {
  authenticated: boolean;
  creating: boolean;
  onCreate: (name: string, accelerator: AcceleratorName, highMem: boolean) => Promise<void>;
}

export const RuntimeGadget: React.FC<RuntimeGadgetProps> = ({
  authenticated,
  creating,
  onCreate,
}) => {
  const { t } = useI18n();
  const [accelerator, setAccelerator] = useState<AcceleratorName>("L4");
  const [highMem, setHighMem] = useState(false);
  const [sessionName, setSessionName] = useState("colab-l4");
  const [nameEdited, setNameEdited] = useState(false);

  const isSingleShape = SINGLE_SHAPE.has(accelerator);

  const handleSelectAccel = (acc: AcceleratorName) => {
    setAccelerator(acc);
    if (!nameEdited) {
      setSessionName(`colab-${acc.toLowerCase()}`);
    }
    if (SINGLE_SHAPE.has(acc)) {
      setHighMem(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = sessionName.trim();
    if (!clean) return;
    await onCreate(clean, accelerator, isSingleShape ? false : highMem);
  };

  return (
    <section className="aero-gadget" aria-label={t("hardwareRuntime")}>
      <div className="gadget-header">
        <h2 className="gadget-title">{t("hardwareRuntime")}</h2>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="hw-grid" role="group" aria-label="Selecionar acelerador">
          {ACCELERATORS.map((acc) => (
            <button
              key={acc}
              type="button"
              className="hw-chip"
              aria-pressed={accelerator === acc}
              onClick={() => handleSelectAccel(acc)}
            >
              {acc}
            </button>
          ))}
        </div>

        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: 6,
            fontSize: 12,
            color: isSingleShape ? "var(--text-muted)" : "var(--text-primary)",
            marginBottom: 8,
            cursor: isSingleShape ? "not-allowed" : "pointer",
          }}
        >
          <input
            type="checkbox"
            checked={!isSingleShape && highMem}
            disabled={isSingleShape}
            onChange={(e) => setHighMem(e.target.checked)}
          />
          <span>High-RAM {isSingleShape ? "(unico shape)" : "(Pro / Pro+)"}</span>
        </label>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <label htmlFor="new-session-name" className="sr-only">
            Nome da sessao
          </label>
          <input
            id="new-session-name"
            type="text"
            className="aero-input"
            value={sessionName}
            onChange={(e) => {
              setNameEdited(true);
              setSessionName(e.target.value);
            }}
            placeholder={t("sessionPlaceholder")}
          />
          <button
            type="submit"
            className="gel-btn gel-btn--emerald"
            disabled={!authenticated || creating || !sessionName.trim()}
          >
            {creating ? t("allocatingVm") : t("startSession")}
          </button>
        </div>
      </form>
    </section>
  );
};
