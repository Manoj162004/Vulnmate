# VulnMate Technology Stack

## Backend

| Component | Choice | Reason |
|-----------|--------|--------|
| Language | Python 3.11+ | Rich AI/security tooling ecosystem |
| Web Framework | FastAPI | Async-first, WebSocket support, auto OpenAPI docs |
| ASGI Server | Uvicorn | High-performance ASGI server for FastAPI |
| Database | SQLite (dev) / PostgreSQL (prod) | SQLite for lightweight local setup; Postgres scales |
| ORM | SQLAlchemy 2.0 | Async support, flexible |
| Proxy Engine | mitmproxy | Mature, scriptable MITM library |
| HTTP Client | httpx | Async HTTP client for the repeater |
| AI Framework | LangChain + CrewAI | LangChain for tools/chains; CrewAI for multi-agent orchestration |
| LLM Provider | OpenAI GPT-4 (configurable) | Best-in-class reasoning; can swap to local Ollama |
| Validation | Pydantic v2 | Built-in with FastAPI, fast |
| Env Management | python-dotenv | Standard .env file management |
| Testing | pytest + pytest-asyncio | Comprehensive async test support |

## Frontend

| Component | Choice | Reason |
|-----------|--------|--------|
| Shell | Electron | Cross-platform desktop app with OS-level access |
| UI Framework | Vue 3 + Vite | Reactive, fast dev experience, Composition API |
| State Management | Pinia | Official Vue 3 store, simpler than Vuex |
| Terminal UI | xterm.js | Industry standard browser-based terminal |
| HTTP Client | Axios | Well-tested, interceptors, request cancellation |
| Styling | Tailwind CSS | Utility-first, fast custom dark-theme implementation |
| Code Editor | Monaco Editor | VS Code-level editing for request/response bodies |

## Infrastructure

| Component | Choice | Reason |
|-----------|--------|--------|
| Containerization | Docker + Docker Compose | Reproducible environment, easy deployment |
| Process Management | Supervisor / PM2 | Keep backend alive inside Docker |
| Packaging | electron-builder | Multi-platform .exe/.dmg/.AppImage |

## Communication

| Pattern | Technology | Use Case |
|---------|-----------|----------|
| REST API | FastAPI routes | Standard CRUD, proxy control, AI queries |
| WebSocket | FastAPI WebSocket | Real-time terminal output, proxy events, agent logs |
| IPC | Electron contextBridge | Secure renderer ↔ main process communication |
