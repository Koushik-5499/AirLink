"""
FastAPI Backend Application & Frontend Static Mounting
Location: /data/AirLink/backend/api.py
Strictly bound to 127.0.0.1 by default. No database. All measurements live.
"""

import asyncio
import ipaddress
import re
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from backend.config import FRONTEND_DIR
from backend.logging_utils import configure_logging
from backend.routes.rest import router as rest_router
from backend.routes.websocket import router as ws_router
from backend.wifi.connection_manager import ConnectionManager
from backend.state import StateManager

logger = configure_logging()

state_manager = StateManager.get_instance()
connection_manager = ConnectionManager.get_instance()


async def live_ping_worker():
    """
    Background worker that continuously streams live ICMP ping packets (requests and replies)
    along with the active connected Wi-Fi channel into the live terminal.
    """
    seq = 0
    while True:
        try:
            await asyncio.sleep(1.0)
            if not state_manager.active_websockets:
                continue
            if not getattr(state_manager, "ping_stream_enabled", True):
                continue

            link = state_manager.state.current_connection
            if not link.connected:
                seq += 1
                state_manager.add_terminal_log(
                    f"<! [seq={seq}] Wi-Fi disconnected – waiting for channel association...",
                    "ping_timeout",
                    "ping",
                )
                continue

            target = link.gateway_ip or "1.1.1.1"
            channel_str = f"Ch {link.channel} ({link.band})" if link.channel else "Wi-Fi"
            seq += 1

            state_manager.add_terminal_log(
                f"-> PING send (seq={seq}) to {target} via {channel_str}",
                "ping_out",
                "ping",
            )

            t0 = time.perf_counter()
            proc = await asyncio.create_subprocess_exec(
                "ping", "-c", "1", "-W", "1", target,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout_data, _ = await proc.communicate()
            duration_ms = (time.perf_counter() - t0) * 1000

            if proc.returncode == 0:
                stdout_str = stdout_data.decode("utf-8", errors="replace")
                ttl_m = re.search(r"ttl=(\d+)", stdout_str)
                ttl_str = f"ttl={ttl_m.group(1)} " if ttl_m else ""
                time_m = re.search(r"time=([\d\.]+)\s*ms", stdout_str)
                rtt = float(time_m.group(1)) if time_m else duration_ms

                state_manager.add_terminal_log(
                    f"<- 64 bytes from {target}: icmp_seq={seq} {ttl_str}time={rtt:.2f} ms [{channel_str}]",
                    "ping_in",
                    "ping",
                )
            else:
                state_manager.add_terminal_log(
                    f"<! Request timeout for icmp_seq={seq} to {target} [{channel_str}]",
                    "ping_timeout",
                    "ping",
                )
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.debug(f"Ping worker exception: {e}")
            await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    state_manager.set_event_loop(loop)
    asyncio.create_task(asyncio.to_thread(state_manager.refresh_scan, False))
    ping_task = asyncio.create_task(live_ping_worker())
    yield
    ping_task.cancel()
    connection_manager.emergency_restore()


app = FastAPI(
    title="AirLink – Smart Wi-Fi Optimizer",
    description="Live, database-free Wi-Fi optimizer and smart access point switching engine.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enforce strict localhost CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _is_allowed_client(client_host: str) -> bool:
    if client_host in ("127.0.0.1", "::1", "localhost", "testclient"):
        return True
    try:
        ip = ipaddress.ip_address(client_host)
        return ip.is_loopback or ip.is_private
    except ValueError:
        return False


@app.middleware("http")
async def enforce_localhost_only(request: Request, call_next):
    client_host = request.client.host if request.client else ""
    if not _is_allowed_client(client_host):
        return JSONResponse(
            status_code=403,
            content={"detail": "Access denied: Only localhost and private LAN clients are permitted."},
        )
    return await call_next(request)


# Mount frontend static assets
FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Register REST and WebSocket routes
app.include_router(rest_router)
app.include_router(ws_router)


@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(
        content="<h1>AirLink – Smart Wi-Fi Optimizer</h1><p>Frontend not found.</p>"
    )

