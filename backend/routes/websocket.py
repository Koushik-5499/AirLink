"""
WebSocket Endpoint for AirLink – Smart Wi-Fi Optimizer
Location: /data/AirLink/backend/routes/websocket.py
"""

import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.models import TerminalCommandRequest
from backend.routes.rest import run_terminal_command
from backend.state import StateManager

router = APIRouter()
state_manager = StateManager.get_instance()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state_manager.add_websocket(websocket)
    try:
        init_payload = {
            "type": "init",
            "state": state_manager.state.model_dump(),
            "logs": state_manager.get_terminal_logs(100),
        }
        await websocket.send_text(json.dumps(init_payload))
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
            elif data == "refresh":
                await asyncio.to_thread(state_manager.refresh_scan, True)
            else:
                try:
                    parsed = json.loads(data)
                    if parsed.get("type") == "run_cmd":
                        cmd_str = parsed.get("command", "")
                        if cmd_str:
                            req = TerminalCommandRequest(command=cmd_str)
                            await run_terminal_command(req)
                except Exception:
                    pass
    except WebSocketDisconnect:
        state_manager.remove_websocket(websocket)
    except Exception:
        state_manager.remove_websocket(websocket)

