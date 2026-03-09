"""
VulnMate Backend - FastAPI Entry Point
"""
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

# Load environment variables from project root
from pathlib import Path
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)

# Logging configuration
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("vulnmate")

# Import routers
from routes.terminal import router as terminal_router
from routes.proxy import router as proxy_router
from routes.repeater import router as repeater_router
from routes.agents import router as agents_router
from websocket.manager import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup & shutdown lifecycle."""
    import asyncio
    from websocket.manager import manager
    manager.main_loop = asyncio.get_running_loop()
    logger.info(f"VulnMate backend starting up (Model: {os.getenv('DEFAULT_MODEL', 'gpt-4o-mini-default')})...")
    yield
    logger.info("VulnMate backend shutting down...")


app = FastAPI(
    title="VulnMate API",
    description="AI-Powered Hybrid Pentesting Platform Backend",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Middleware ───────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(terminal_router, prefix="/api/terminal", tags=["Terminal"])
app.include_router(proxy_router, prefix="/api/proxy", tags=["Proxy"])
app.include_router(repeater_router, prefix="/api/repeater", tags=["Repeater"])
app.include_router(agents_router, prefix="/api/ai", tags=["AI Agents"])
app.include_router(ws_router, tags=["WebSocket"])


# ── Health Check ─────────────────────────────────────────────────────────────
@app.get("/api/health", tags=["Health"])
async def health_check():
    """Server liveness check."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "service": "VulnMate Backend",
    }


# ── Entry point ──────────────────────────────────────────────────────────────
def run():
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.getenv("BACKEND_HOST", "127.0.0.1"),
        port=int(os.getenv("BACKEND_PORT", 8000)),
        reload=os.getenv("DEBUG", "True").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    run()
