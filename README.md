# AI Classroom Engagement Monitoring System

A real-time AI-powered system that analyzes classroom engagement by detecting student attention levels, behaviors, and participation patterns using computer vision.

## Features

- **Real-time Person Detection**: Uses YOLOv8 for detecting students and objects (phones)
- **Multi-Object Tracking**: ByteTrack algorithm maintains consistent student IDs across frames
- **Head Pose Estimation**: MediaPipe-based 6DoF head pose detection (pitch, yaw, roll)
- **Facial Expression Analysis**: DeepFace integration for emotion detection
- **Engagement Scoring**: Weighted algorithm combining pose, expression, and behavior
- **Live Dashboard**: React-based real-time visualization with charts and alerts
- **Data Persistence**: SQLite database for session history and analytics

## Architecture

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│   Webcam/Video  │────▶│  Processing Pipeline │────▶│  React Dashboard│
└─────────────────┘     │  ┌────────────────┐  │     └─────────────────┘
                        │  │ YOLOv8 Detect  │  │            ▲
                        │  └───────┬────────┘  │            │
                        │          ▼           │            │
                        │  ┌────────────────┐  │     ┌──────┴──────┐
                        │  │ ByteTrack      │  │     │  WebSocket  │
                        │  └───────┬────────┘  │     └─────────────┘
                        │          ▼           │            ▲
                        │  ┌────────────────┐  │            │
                        │  │ MediaPipe Pose │  │     ┌──────┴──────┐
                        │  └───────┬────────┘  │     │  FastAPI    │
                        │          ▼           │     └─────────────┘
                        │  ┌────────────────┐  │            ▲
                        │  │ DeepFace       │  │            │
                        │  └───────┬────────┘  │     ┌──────┴──────┐
                        │          ▼           │     │   SQLite    │
                        │  ┌────────────────┐  │     └─────────────┘
                        │  │ Engagement     │  │
                        │  │ Scoring        │  │
                        │  └────────────────┘  │
                        └──────────────────────┘
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- Webcam or video source
- GPU recommended (CUDA-enabled for faster inference)

## Installation

### Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install
```

## Running the Application

### 1. Start the Backend Server

```bash
cd backend
source venv/bin/activate  # On Windows: venv\Scripts\activate
python main.py
```

The backend will start on `http://localhost:8000`

### 2. Start the Frontend Development Server

```bash
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:5173`

### 3. Open the Dashboard

Navigate to `http://localhost:5173` in your browser. The dashboard will automatically connect to the backend and start displaying real-time engagement data.

## Configuration

Edit `backend/config.py` to customize settings:

```python
# Video Processing
camera_index: int = 0          # Webcam index (0 for default)
processing_fps: int = 10       # Target processing FPS
expression_interval: int = 5   # Run expression analysis every N frames

# Engagement Thresholds
attentive_threshold: float = 0.7    # Score above = attentive
distracted_threshold: float = 0.4   # Score below = distracted

# Model Settings
yolo_model: str = "yolov8n.pt"      # YOLO model variant
confidence_threshold: float = 0.5   # Detection confidence
```

## Engagement States

| State | Criteria | Color |
|-------|----------|-------|
| Attentive | Score > 70%, head forward, no phone | Green |
| Neutral | Score 40-70% | Yellow |
| Distracted | Score < 40%, looking away | Red |
| Using Phone | Phone detected in ROI | Purple |
| Head Down | Pitch > 30° (looking down) | Orange |

## API Endpoints

### REST API

- `GET /api/sessions` - List all monitoring sessions
- `POST /api/sessions/start` - Start a new session
- `POST /api/sessions/{id}/stop` - End a session
- `GET /api/sessions/{id}/stats` - Get session statistics
- `GET /api/sessions/{id}/timeline` - Get engagement timeline
- `GET /api/pipeline/status` - Get video pipeline status

### WebSocket

- `WS /ws/live` - Real-time engagement data stream

## Project Structure

```
classroom-monitoring/
├── backend/
│   ├── main.py                 # FastAPI entry point
│   ├── config.py               # Configuration settings
│   ├── requirements.txt        # Python dependencies
│   ├── models/
│   │   ├── detector.py         # YOLOv8 detection
│   │   ├── tracker.py          # ByteTrack tracking
│   │   ├── pose_estimator.py   # MediaPipe head pose
│   │   └── expression.py       # DeepFace expressions
│   ├── processing/
│   │   ├── video_pipeline.py   # Main processing loop
│   │   └── engagement.py       # Scoring algorithm
│   ├── api/
│   │   ├── routes.py           # REST endpoints
│   │   └── websocket.py        # WebSocket handlers
│   └── database/
│       ├── models.py           # SQLAlchemy models
│       └── crud.py             # Database operations
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── components/
│       │   ├── LiveFeed.jsx
│       │   ├── EngagementChart.jsx
│       │   ├── StudentList.jsx
│       │   ├── ClassroomStats.jsx
│       │   └── AlertPanel.jsx
│       └── hooks/
│           └── useWebSocket.js
└── README.md
```

## Performance Tips

1. **Use GPU acceleration**: Install CUDA-enabled PyTorch for faster inference
2. **Lower resolution**: Reduce `frame_width` and `frame_height` in config
3. **Reduce FPS**: Lower `processing_fps` for less powerful hardware
4. **Skip expression analysis**: Increase `expression_interval` (DeepFace is expensive)

## Troubleshooting

### Camera not detected
- Check camera index in `config.py` (try 0, 1, 2)
- Ensure camera permissions are granted
- Verify camera works with other applications

### Models downloading slowly
- First run downloads YOLOv8 and DeepFace models
- This is normal and only happens once
- Models are cached in `~/.cache/`

### WebSocket connection issues
- Ensure backend is running on port 8000
- Check browser console for CORS errors
- Verify firewall allows WebSocket connections

### Low FPS
- Enable GPU acceleration
- Reduce frame resolution
- Increase expression_interval
- Use yolov8n.pt (nano) instead of larger models

## License

MIT License - See LICENSE file for details.

## Acknowledgments

- [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics)
- [MediaPipe](https://google.github.io/mediapipe/)
- [DeepFace](https://github.com/serengil/deepface)
- [FastAPI](https://fastapi.tiangolo.com/)
- [React](https://reactjs.org/)
- [Recharts](https://recharts.org/)
