"""WebSocket handlers for real-time engagement streaming."""

import asyncio
import json
from datetime import datetime
from typing import Set, Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from config import settings
from database import (
    create_session,
    get_active_session,
    save_classroom_metrics,
    save_engagement_snapshots_batch,
)
from processing.video_pipeline import ProcessedFrame


router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections for real-time updates."""
    
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket):
        """Accept and track a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)
        print(f"Client connected. Total connections: {len(self.active_connections)}")
    
    async def disconnect(self, websocket: WebSocket):
        """Remove a disconnected WebSocket."""
        async with self._lock:
            self.active_connections.discard(websocket)
        print(f"Client disconnected. Total connections: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        if not self.active_connections:
            return
        
        # Serialize message once
        message_str = json.dumps(message)
        
        # Track disconnected clients
        disconnected = set()
        
        async with self._lock:
            for connection in self.active_connections:
                try:
                    await connection.send_text(message_str)
                except Exception as e:
                    print(f"Error sending to client: {e}")
                    disconnected.add(connection)
        
        # Clean up disconnected clients
        if disconnected:
            async with self._lock:
                self.active_connections -= disconnected
    
    @property
    def connection_count(self) -> int:
        """Get number of active connections."""
        return len(self.active_connections)


# Global connection manager
manager = ConnectionManager()


class EngagementBroadcaster:
    """Handles broadcasting engagement data to WebSocket clients."""
    
    def __init__(self):
        self.current_session_id: Optional[int] = None
        self._metrics_buffer = []
        self._snapshots_buffer = []
        self._last_db_write = datetime.now()
        self._db_write_interval = 5.0  # seconds
    
    async def handle_processed_frame(self, processed_frame: ProcessedFrame):
        """Handle a processed frame from the video pipeline."""
        # Prepare message for WebSocket
        message = {
            "type": "engagement_update",
            "timestamp": processed_frame.timestamp.isoformat(),
            "frame_number": processed_frame.frame_number,
            "frame": processed_frame.frame_base64,
            "processing_time_ms": round(processed_frame.processing_time_ms, 1),
            "classroom": processed_frame.classroom_engagement.to_dict(),
        }
        
        # Broadcast to all connected clients
        await manager.broadcast(message)
        
        # Buffer data for database write
        if self.current_session_id:
            self._metrics_buffer.append(processed_frame.classroom_engagement)
            self._snapshots_buffer.extend(
                processed_frame.classroom_engagement.students
            )
            
            # Write to database periodically
            elapsed = (datetime.now() - self._last_db_write).total_seconds()
            if elapsed >= self._db_write_interval:
                await self._flush_to_database()
    
    async def _flush_to_database(self):
        """Flush buffered data to database."""
        if not self.current_session_id:
            return
        
        # Save classroom metrics
        if self._metrics_buffer:
            # Save just the last metric (or aggregate them)
            latest_metrics = self._metrics_buffer[-1]
            await save_classroom_metrics(self.current_session_id, latest_metrics)
            self._metrics_buffer.clear()
        
        # Save engagement snapshots
        if self._snapshots_buffer:
            await save_engagement_snapshots_batch(
                self.current_session_id, 
                self._snapshots_buffer
            )
            self._snapshots_buffer.clear()
        
        self._last_db_write = datetime.now()
    
    async def start_session(self) -> int:
        """Start a new monitoring session."""
        # Check for existing active session
        active = await get_active_session()
        if active:
            self.current_session_id = active.id
            return active.id
        
        # Create new session
        session = await create_session()
        self.current_session_id = session.id
        return session.id
    
    async def stop_session(self):
        """Stop the current session and flush data."""
        if self.current_session_id:
            await self._flush_to_database()
            self.current_session_id = None


# Global broadcaster
broadcaster = EngagementBroadcaster()


@router.websocket("/ws/live")
async def websocket_live_feed(websocket: WebSocket):
    """WebSocket endpoint for real-time engagement data."""
    await manager.connect(websocket)
    
    # Get video pipeline from app state via websocket scope
    app = websocket.scope.get("app")
    pipeline = getattr(app.state, "video_pipeline", None) if app else None
    
    # Subscribe to pipeline updates
    if pipeline:
        pipeline.subscribe(broadcaster.handle_processed_frame)
        
        # Start session if not already active
        session_id = await broadcaster.start_session()
        
        # Send initial connection message
        await websocket.send_json({
            "type": "connected",
            "session_id": session_id,
            "message": "Connected to live engagement feed",
        })
    else:
        await websocket.send_json({
            "type": "error",
            "message": "Video pipeline not available",
        })
    
    try:
        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Wait for messages from client (ping/pong, commands)
                data = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=30.0
                )
                
                # Handle client messages
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
                elif data.get("type") == "get_status":
                    status = {
                        "type": "status",
                        "pipeline": pipeline.get_current_state() if pipeline else None,
                        "connections": manager.connection_count,
                        "session_id": broadcaster.current_session_id,
                    }
                    await websocket.send_json(status)
                    
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await websocket.send_json({"type": "ping"})
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        # Clean up
        if pipeline:
            pipeline.unsubscribe(broadcaster.handle_processed_frame)
        await manager.disconnect(websocket)


@router.get("/ws/stats")
async def websocket_stats():
    """Get WebSocket connection statistics."""
    return {
        "active_connections": manager.connection_count,
        "current_session_id": broadcaster.current_session_id,
    }
