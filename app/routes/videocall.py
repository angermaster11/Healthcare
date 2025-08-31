# video_call.py
import uuid
from datetime import datetime, timedelta
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException,Request
from pydantic import BaseModel
from typing import Dict, List
from routes.graph import send_to_sms
import json
import asyncio

router = APIRouter(prefix="/api/video-call", tags=["video-call"])

# In-memory storage for active calls (in production, use Redis or a database)
active_calls: Dict[str, Dict] = {}

class CallRequest(BaseModel):
    user_id: str
    user_name: str

class ConnectionManager:
    def __init__(self):
        # call_id -> list[WebSocket]
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, call_id: str):
        # Accept connection
        await websocket.accept()
        if call_id not in self.active_connections:
            self.active_connections[call_id] = []
        self.active_connections[call_id].append(websocket)

    def disconnect(self, websocket: WebSocket, call_id: str):
        if call_id in self.active_connections:
            try:
                self.active_connections[call_id].remove(websocket)
            except ValueError:
                pass
            if len(self.active_connections[call_id]) == 0:
                del self.active_connections[call_id]

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str, call_id: str, exclude: WebSocket = None):
        if call_id in self.active_connections:
            # Copy list to avoid mutation during iteration
            for connection in list(self.active_connections[call_id]):
                if connection != exclude:
                    try:
                        await connection.send_text(message)
                    except Exception:
                        # Remove broken connections
                        self.disconnect(connection, call_id)

manager = ConnectionManager()

@router.post("/create")
async def create_video_call(request: CallRequest):
    call_id = str(uuid.uuid4())[:8].upper()
    expires_at = datetime.utcnow() + timedelta(hours=1)

    active_calls[call_id] = {
        "call_id": call_id,
        "created_by": request.user_id,
        "created_by_name": request.user_name,
        "created_at": datetime.utcnow(),
        "expires_at": expires_at,
        "participants": []
    }

    return {"call_id": call_id, "expires_at": expires_at.isoformat()}

@router.post("/join/{call_id}")
async def join_video_call(call_id: str, request: CallRequest):
    if call_id not in active_calls:
        raise HTTPException(status_code=404, detail="Call not found")

    call = active_calls[call_id]

    # Check expiry
    if datetime.utcnow() > call["expires_at"]:
        # cleanup
        del active_calls[call_id]
        raise HTTPException(status_code=410, detail="Call has expired")

    # Add participant if not exists
    if request.user_id not in [p["user_id"] for p in call["participants"]]:
        call["participants"].append({
            "user_id": request.user_id,
            "user_name": request.user_name,
            "joined_at": datetime.utcnow()
        })

    return {"status": "joined", "call_id": call_id}

@router.post("/end/{call_id}")
async def end_video_call(call_id: str):
    if call_id in active_calls:
        # Notify connected websockets
        if call_id in manager.active_connections:
            for connection in list(manager.active_connections[call_id]):
                try:
                    await connection.send_json({
                        "type": "call_ended",
                        "message": "Call ended by host"
                    })
                except Exception:
                    pass

        # Clean up
        if call_id in manager.active_connections:
            del manager.active_connections[call_id]
        del active_calls[call_id]

    return {"status": "ended", "call_id": call_id}

@router.websocket("/ws/{call_id}")
async def websocket_endpoint(websocket: WebSocket, call_id: str):
    # Verify call exists
    if call_id not in active_calls:
        await websocket.close(code=1008, reason="Call not found")
        return

    await manager.connect(websocket, call_id)

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
            except Exception:
                # ignore malformed
                continue

            msg_type = message.get("type")
            if msg_type in ("offer", "answer", "ice-candidate", "leave"):
                # Broadcast the payload to other participants (exclude sender)
                await manager.broadcast(json.dumps(message), call_id, exclude=websocket)
            else:
                # Unknown message types can be ignored or logged
                await manager.broadcast(json.dumps({
                    "type": "unknown_message",
                    "payload": message
                }), call_id, exclude=websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, call_id)
        # Notify other participants that someone disconnected
        await manager.broadcast(json.dumps({
            "type": "participant_left",
            "call_id": call_id
        }), call_id)

# Background cleanup runner (to be scheduled from main app startup)
async def cleanup_expired_calls():
    while True:
        now = datetime.utcnow()
        expired_calls = []

        for call_id, call in list(active_calls.items()):
            if now > call["expires_at"]:
                expired_calls.append(call_id)

        for cid in expired_calls:
            if cid in active_calls:
                del active_calls[cid]
            if cid in manager.active_connections:
                for connection in list(manager.active_connections[cid]):
                    try:
                        await connection.send_json({
                            "type": "call_ended",
                            "message": "Call has expired"
                        })
                    except Exception:
                        pass
                del manager.active_connections[cid]

        # Run every 5 minutes
        await asyncio.sleep(300)

@router.post("/send_alert")
async def send_alerts(request: Request):
    data = await request.json()
    message = data.get("message")
    res = send_to_sms(message) 
    print(res)  # your custom function
    return {"status": "success", "result": res}
