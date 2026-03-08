# VulnMate

> **Hybrid AI-Powered Penetration Testing Platform**

VulnMate is a multi-agent AI platform for web application penetration testing and bug bounty hunting. It orchestrates specialized AI agents working collaboratively to automate reconnaissance, traffic analysis, vulnerability scanning, payload crafting, and PoC generation—while keeping the human operator in control.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🤖 **Multi-Agent AI** | Coordinator, Terminal, Traffic, Scanner, and Exploit agents cooperate in real time |
| 🖥️ **AI Terminal** | Integrated PTY terminal with command suggestions, auto-execution, and output analysis |
| 🔀 **MITM Proxy** | Full HTTP/HTTPS interception with Burp-like Interceptor and Repeater |
| 📡 **Live Dashboard** | Real-time agent activity, request logs, and findings |
| 🎯 **Hybrid Control** | Fully automated, but guided by manual user prompts |

## 🏗️ Architecture

```
┌─────────────────────────────────────────────┐
│              Electron Desktop App            │
│  ┌──────────┐ ┌──────────┐ ┌─────────────┐  │
│  │ Terminal  │ │  Proxy   │ │ AI Dashboard│  │
│  │  (xterm) │ │ Intercept│ │   (Vue 3)   │  │
│  └────┬─────┘ └────┬─────┘ └──────┬──────┘  │
└───────┼────────────┼──────────────┼─────────┘
        │            │   WebSocket  │ REST API
┌───────▼────────────▼──────────────▼─────────┐
│           FastAPI Backend (Python)           │
│  ┌──────────┐ ┌──────────┐ ┌─────────────┐  │
│  │ Terminal │ │  MITM    │ │  Agent      │  │
│  │ Session  │ │  Proxy   │ │ Orchestrator│  │
│  └──────────┘ └──────────┘ └─────────────┘  │
│         LangChain / CrewAI Agents            │
└─────────────────────────────────────────────┘
```

## 🚀 Quick Start

```bash
# 1. Clone repository
git clone https://github.com/your-repo/vulnmate.git && cd vulnmate

# 2. Setup Python backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env to add your OPENAI_API_KEY

# 4. Start backend
cd backend && uvicorn main:app --reload

# 5. Setup & start frontend (new terminal)
cd frontend && npm install && npm run dev
```

## 🗂️ Project Structure

```
vulnmate/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── terminal/            # PTY terminal management
│   ├── proxy/               # MITM proxy engine
│   ├── agents/              # AI agent definitions
│   ├── websocket/           # Real-time connection manager
│   ├── routes/              # API route handlers
│   └── tests/               # Unit & integration tests
├── frontend/
│   ├── electron/            # Electron main process
│   └── src/
│       ├── components/      # Vue components
│       ├── services/        # API & WebSocket clients
│       ├── stores/          # Pinia state management
│       └── views/           # Page views
├── docs/                    # Documentation
├── scripts/                 # Utility scripts
├── .env.example             # Environment template
├── Project_Scope.md
└── TECH_STACK.md
```

## 📄 License
MIT License - See [LICENSE](LICENSE) for details.
