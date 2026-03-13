# Face Attendance Backend (FastAPI)

A FastAPI-based backend service for face recognition and attendance tracking using the InsightFace (Buffalo) ML model.

## Features

-  **Face Registration**: Upload student photos and register faces
-  **Real-time Face Recognition**: Recognize faces from images and videos
-  **Attendance Tracking**: Automatic attendance marking with similarity scores
-  **Multi-user Support**: Different API keys for student/admin operations
-  **Video Processing**: Process videos with configurable frame sampling
-  **Database Storage**: SQLite for attendance logs and user management

## System Requirements

- Python 3.8+
- 4GB+ RAM (8GB+ recommended for video processing)
- CUDA 11.x (optional, for GPU acceleration)
- 500MB free disk space

## Installation

### 1. Clone the repository
```bash
git clone https://github.com/yourusername/face-attendance-backend.git
cd face-attendance-backend
```

### 2. Create virtual environment
```bash
python -m venv venv

# On Windows
venv\Scripts\activate

# On Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Download AI Models

The Buffalo face recognition model is required. Download from:
- **Official Link**: https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip

Extract to: `models/buffalo_l/`

```bash
# Expected structure:
models/
  buffalo_l/
    w600k_r50.onnx      (166 MB)
    1k3d68.onnx         (137 MB)
    det_10g.onnx        (16 MB)
    2d106det.onnx       (5 MB)
    genderage.onnx      (1 MB)
```

### 5. Configuration

Create `.env` file in project root:
```
API_KEY_ADMIN=admin123
API_KEY_STUDENT=student123
DATABASE_URL=sqlite:///./attendance.db
LOG_LEVEL=INFO
```

## Running the Server

### Development
```bash
python main.py
```

Server starts at: `http://localhost:8000`

API documentation: `http://localhost:8000/docs`

### Production
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 2
```

## API Endpoints

### Health Check
```
POST /health/
Response: {"status": "healthy", "ml_engine": "ready"}
```

### Register Student
```
POST /register/?name=StudentName
Headers: X-API-Key: admin123
Body: multipart/form-data with image files
Response: {"status": "registered", "user_id": "..."}
```

### Recognize Face (Image)
```
POST /recognize/
Headers: X-API-Key: admin123 or student123
Body: multipart/form-data with single image
Query: ?threshold=0.45 (optional)
Response: {"recognized": true, "user_id": "...", "similarity": 0.95}
```

### Recognize Video
```
POST /recognize-video/
Headers: X-API-Key: admin123
Body: multipart/form-data with video file
Query:
  - ?auto_attend=true/false
  - ?threshold=0.45
  - ?sample_fps=1.0
  - ?max_frames=120
Response: {"detections": [...], "attendance_marked": true}
```

### Mark Attendance
```
POST /auto-attend/
Headers: X-API-Key: admin123 or student123
Body: {"user_id": "...", "similarity": 0.95}
Response: {"attendance_id": "...", "timestamp": "2024-03-14T10:30:00"}
```

### Get User Profile
```
GET /users/{user_id}
Headers: X-API-Key: admin123
Response: {"user_id": "...", "name": "...", "email": "...", "registered_date": "..."}
```

### Get Attendance (Date Range)
```
GET /attendance/range?start_date=2024-03-01&end_date=2024-03-14
Headers: X-API-Key: admin123
Response: {"records": [...], "total": 150}
```

## Authentication

The API uses header-based authentication:
- **Header**: `X-API-Key`
- **Admin Key**: `admin123` (for registration, video processing)
- **Student Key**: `student123` (for recognition, attendance marking)

## Database Schema

### Users Table
```sql
CREATE TABLE users (
  user_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT,
  roll_number TEXT,
  face_encoding BLOB,
  registered_date TIMESTAMP
);
```

### Attendance Table
```sql
CREATE TABLE attendance (
  attendance_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  timestamp TIMESTAMP,
  similarity REAL,
  source TEXT  -- 'image', 'video', 'manual'
);
```

## Troubleshooting

### "404 Not Found" Error
- Ensure all endpoints have trailing slashes: `/register/`, `/recognize/`, etc.
- Check API key is valid and matches endpoint requirements

### "403 Forbidden" Error
- Verify API key header: `X-API-Key: admin123`
- Check if operation requires admin key (registration, video processing)

### ONNX Runtime Error
- Ensure all Buffalo model files are in `models/buffalo_l/`
- Try: `pip install onnxruntime-gpu` for GPU support

### Memory Issues on Video Processing
- Reduce `max_frames` parameter
- Lower `sample_fps` value
- Process shorter videos first

## Performance Tips

1. **Image Recognition**: ~200-500ms per image
2. **Video Processing**: ~50ms per frame (depends on sample_fps)
3. **Batch Processing**: Not yet implemented, process one at a time
4. **GPU Acceleration**: 3-5x faster with CUDA-enabled ONNX Runtime

## Development

### Project Structure
```
face-attendance-backend/
  api/
    main.py          # FastAPI app initialization
    routes/          # Endpoint definitions
    models.py        # Pydantic models
  core_engine/
    face_engine.py   # Face recognition logic
    db_manager.py    # Database operations
  models/            # AI models (download separately)
  requirements.txt   # Python dependencies
  .env              # Configuration (not in repo)
  .gitignore        # Git ignore rules
```

### Running Tests
```bash
pytest tests/ -v
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push to branch: `git push origin feature/amazing-feature`
5. Open Pull Request

## License

This project is licensed under the MIT License - see LICENSE file for details.

## Citation

This project uses:
- **InsightFace**: https://github.com/deepinsight/insightface
- **FastAPI**: https://fastapi.tiangolo.com/
- **ONNX Runtime**: https://onnxruntime.ai/

## Support

For issues and questions:
- Create an issue on GitHub
- Check existing issues for solutions
- Review API documentation at `/docs` endpoint

---

**Last Updated**: March 2026
**Version**: 1.0.0
