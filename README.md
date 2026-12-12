# AeroLAB

Desktop control hub for **Google Colab CLI (`google-colab-cli`)** with a Frutiger Aero interface, bilingual UI (`PT-BR` / `EN` switcher), live Compute Units & GPU/VRAM telemetry, Hugging Face token integration, Prompt Hub, and open `.colab-model.json` auto-sync.

Zero pre-installed models. Zero hardcoded accounts. Bring your own Hugging Face models.

---

Languages / Idiomas: [English](#english) | [Portugues (PT-BR)](#portugues-pt-br)

---

<a id="english"></a>
## English

### Highlights

| Area | What AeroLAB Does |
|---|---|
| **Google Colab Sync** | Real-time Compute Units balance, burn rate (`CU/hr`), estimated remaining hours, and active VM/session management. |
| **GPU & VRAM Monitor** | Starts completely `null` (unconfigured) until you detect live hardware via `nvidia-smi`, import a model manifest, or configure it manually. |
| **Open Model Hub** | Starts clean with zero models. Import by pasting AI output, dropping `.colab-model.json` files, or editing `models/` on disk (live file watcher + SSE). |
| **Prompt Hub (2 Prompts)** | (1) Add any model via Hugging Face (`[put the model name here]`); (2) Find the top 3 models for your task + GPU (`T4`, `L4`, `A100`). |
| **Hugging Face Integration** | Built-in button that opens `https://huggingface.co/settings/tokens` and stores your token strictly locally with automatic log redaction. |
| **Live Logs Console** | Collapsible SSE drawer streaming Hugging Face downloads and remote VM execution output in real time. |
| **Bilingual & Demo Mode** | Instant `PT` / `EN` switcher in the top bar and `--demo` flag to explore the full UI without a Google account. |

### Installation (Windows)

#### Option 1: Windows Installer (Recommended)
1. Open the [Releases](https://github.com/theSenf3i/AeroLAB/releases) page.
2. Download **`AeroLAB-Installer-v1.0.0.exe`** (or `AeroLAB-portable-win64-v1.0.0.zip` if you prefer portable).
3. Run `AeroLAB-Installer-v1.0.0.exe` and choose the installation folder you want.
4. Launch **AeroLAB** from the Start Menu or Desktop shortcut (a **Demo Mode** shortcut is also included).
5. To connect a real Google Colab account, install the official CLI once:
   ```powershell
   uv tool install google-colab-cli
   ```

#### Option 2: Run from Source
```powershell
git clone https://github.com/theSenf3i/AeroLAB.git
cd AeroLAB

# 1. Build frontend
cd frontend
npm ci
npm run build
cd ..

# 2. Install backend dependencies
uv sync --project backend --extra dev

# 3. Launch AeroLAB (or add --demo to test without a Google account)
backend\.venv\Scripts\python.exe launcher.py
backend\.venv\Scripts\python.exe launcher.py --demo
```

On Windows you can also double-click `abrir_aerolab.bat`.

### How to Get Your Hugging Face Token
1. Create or log into your account at `https://huggingface.co`.
2. In **AeroLAB**, click **Hugging Face Token** in the top bar, then click **Open Hugging Face Tokens Page** (direct URL: `https://huggingface.co/settings/tokens`).
3. Click **+ Create new token**.
4. Select **Read** (enough for public models and gated repos where you accepted the license), name it `aerolab-local`, and create it.
5. Copy the `hf_...` token, paste it into AeroLAB, and click **Save Token Locally**.
   - Stored only on your machine (`data/hf_config.json` or `~/.aerolab/data/hf_config.json`), masked in API responses, and redacted from live logs.

### How to Connect Google Colab
1. Click **Connect Account** in the top-right corner.
2. Click **Connect Account** inside the modal; AeroLAB opens the Google OAuth2 page (single-tab guard).
3. Approve access, copy the authorization code, and click **Paste & Send**.
4. Your Compute Units and active Colab sessions sync automatically.

---

<a id="portugues-pt-br"></a>
## Portugues (PT-BR)

### O Que E o AeroLAB

O **AeroLAB** e um hub desktop open-source para operar o **Google Colab CLI (`google-colab-cli`)** com visual Frutiger Aero, troca de idioma instantanea (`PT` / `EN`), monitoramento de Compute Units em tempo real, monitor generico de GPU/VRAM, console de logs ao vivo (SSE), integracao com token do Hugging Face e sincronizacao automatica de modelos.

Zero modelos pre-instalados. Zero contas ou tokens embarcados.

### Instalacao (Windows)

#### Opcao 1: Instalador Padrao do Windows (Recomendado)
1. Acesse a pagina de [Releases](https://github.com/theSenf3i/AeroLAB/releases).
2. Baixe o **`AeroLAB-Installer-v1.0.0.exe`** (ou o pacote portatil `AeroLAB-portable-win64-v1.0.0.zip`).
3. Execute o instalador e escolha a pasta onde deseja instalar o programa.
4. Abra o **AeroLAB** pelo Menu Iniciar ou atalho da Area de Trabalho (tambem instala o atalho de **Demo Mode**).
5. Para usar com uma conta Google real, tenha o `google-colab-cli` instalado:
   ```powershell
   uv tool install google-colab-cli
   ```

#### Opcao 2: Rodar pelo Codigo-Fonte
```powershell
git clone https://github.com/theSenf3i/AeroLAB.git
cd AeroLAB

# 1. Compilar o frontend
cd frontend
npm ci
npm run build
cd ..

# 2. Instalar dependencias do backend
uv sync --project backend --extra dev

# 3. Abrir o app (ou use --demo para testar sem conta Google)
backend\.venv\Scripts\python.exe launcher.py
backend\.venv\Scripts\python.exe launcher.py --demo
```

No Windows voce tambem pode abrir direto pelo `abrir_aerolab.bat`.

### Tutorial: Como Pegar e Colocar Seu Token do Hugging Face
1. Entre na sua conta em `https://huggingface.co`.
2. No **AeroLAB**, clique em **Token Hugging Face** na barra superior e depois em **Abrir pagina de Tokens no Hugging Face** (`https://huggingface.co/settings/tokens`).
3. Clique em **+ Create new token**.
4. Selecione o tipo **Read** (leitura), dê um nome como `aerolab-local` e crie o token.
5. Copie o token (`hf_...`), cole no modal do AeroLAB e clique em **Salvar Token Localmente**.
   - O token fica salvo apenas na sua maquina (`data/hf_config.json` ou `~/.aerolab/data/hf_config.json`) e nunca vaza nos logs.

### Tutorial: Como Conectar Sua Conta Google Colab
1. Clique em **Conectar Conta** no canto superior direito.
2. Clique em **Conectar Conta** no modal para abrir o login oficial OAuth2 do Google (trava de 1 aba).
3. Autorize o acesso, copie o codigo do Google e clique em **Colar e Enviar**.
4. Suas Compute Units e sessoes ativas passam a atualizar em tempo real.

### Como Adicionar Modelos pela Aba Prompts
1. Abra a aba **Prompts** e escolha:
   - **Adicionar Modelo (Hugging Face):** preencha `[coloque o nome do modelo aqui]` e mande para qualquer IA.
   - **Top 3 Modelos por GPU:** preencha o que voce quer usar + sua placa de video (`T4`, `L4`, `A100`).
2. Cole a resposta da IA na caixa abaixo e clique em **Importar e Sincronizar**.
3. O AeroLAB salva o manifesto em `models/`, atualiza os requisitos no monitor de GPU/VRAM e transmite o download em tempo real no **Console de Logs ao Vivo**.

---

## License

Released under the [MIT License](LICENSE).
