# API Reference - Face Attendance System

Complete documentation of all FastAPI endpoints.

## 📍 Base URL

```
http://localhost:8000
```

## 🔑 Authentication

All endpoints (except `/health/`) require an `X-API-Key` header:

```bash
curl -H "X-API-Key: your_api_key" http://localhost:8000/api/endpoint
```

### API Keys (from .env file)

```
ADMIN_API_KEY=admin123
TEACHER_API_KEY=teacher123
STUDENT_API_KEY=student123
```

---

## 📋 Endpoints Overview

### 1️⃣ Registration Endpoints

#### `POST /register/`
**Register a new user with face embeddings**

**Role**: Student  
**Parameters**:
- `name` (string, required): User's full name
- `files` (file array, required): Multiple face images (JPEG/PNG)
- `roll_no` (string, optional): Student roll number
- `email` (string, optional): Email address

**Response**:
```json
{
  "status": "success",
  "message": "Registered John Doe with 5 samples.",
  "user_id": "john_doe",
  "user_profile": {
    "user_id": "john_doe",
    "name": "John Doe",
    "roll_no": "CSE001",
    "email": "john@example.com",
    "embedding_count": 5,
    "avg_quality": 0.85,
    "created_at": "2026-03-14T10:30:00",
    "gallery_size": 5
  },
  "diagnostics": [
    {
      "filename": "face1.jpg",
      "status": "face_detected",
      "quality": 0.87
    }
  ]
}
```

**Example**:
```bash
curl -X POST -H "X-API-Key: student123" \
  -F "name=John Doe" \
  -F "roll_no=CSE001" \
  -F "email=john@example.com" \
  -F "files=@face1.jpg" \
  -F "files=@face2.jpg" \
  http://localhost:8000/register/
```

---

### 2️⃣ Recognition Endpoints

#### `POST /recognize/`
**Recognize a face from a single image**

**Role**: Teacher  
**Parameters**:
- `file` (file, required): Face image (JPEG/PNG)
- `threshold` (float, optional): Recognition threshold (0-1, default: 0.45)

**Response**:
```json
{
  "status": "success",
  "user": "john_doe",
  "similarity": 0.8234,
  "is_match": true,
  "message": "Match found",
  "top_candidates": []
}
```

**Example**:
```bash
curl -X POST -H "X-API-Key: teacher123" \
  -F "file=@photo.jpg" \
  "http://localhost:8000/recognize/?threshold=0.45"
```

---

#### `POST /recognize-video/`
**Recognize faces in a video file**

**Role**: Teacher  
**Parameters**:
- `file` (file, required): Video file (MP4/MOV/WebM/AVI/MKV)
- `threshold` (float, optional): Recognition threshold (default: 0.45)
- `sample_fps` (float, optional): Frames per second to sample (default: 1.0)
- `max_frames` (int, optional): Max frames to process (default: 120)
- `auto_attend` (boolean, optional): Auto-log attendance for matches (default: false)

**Response**:
```json
{
  "status": "success",
  "video_summary": {
    "duration_sec": 45.3,
    "total_frames": 1350,
    "fps": 30.0,
    "sampled_frames": 45,
    "processed_frames": 45,
    "faces_detected": 12,
    "matches_found": 10
  },
  "matches": [
    {
      "timestamp_sec": 1.5,
      "user_id": "john_doe",
      "similarity": 0.82,
      "is_match": true
    }
  ],
  "attendance_logged": [
    {
      "timestamp_sec": 1.5,
      "user_id": "john_doe",
      "logged": true,
      "message": "Attendance logged for John Doe",
      "similarity": 0.82
    }
  ]
}
```

**Example**:
```bash
curl -X POST -H "X-API-Key: teacher123" \
  -F "file=@class_video.mp4" \
  "http://localhost:8000/recognize-video/?auto_attend=true&sample_fps=2"
```

---

### 3️⃣ Attendance Endpoints

#### `POST /mark-attendance/{user_id}`
**Manually mark attendance for a user**

**Role**: Teacher  
**Parameters**:
- `user_id` (path, required): User ID to mark attendance for
- `similarity` (float, query, optional): Recognition confidence score

**Response**:
```json
{
  "status": "success",
  "logged": true,
  "message": "Attendance logged for John Doe",
  "user": "John Doe",
  "timestamp": "2026-03-14T14:30:00",
  "is_valid": true,
  "similarity": 0.82
}
```

**Example**:
```bash
curl -X POST -H "X-API-Key: teacher123" \
  "http://localhost:8000/mark-attendance/john_doe?similarity=0.82"
```

---

#### `GET /attendance/today`
**Get today's attendance records**

**Role**: Teacher  
**Parameters**:
- `user_id` (string, optional): Filter by specific user

**Response**:
```json
{
  "status": "success",
  "records": [
    {
      "id": 1,
      "user_id": "john_doe",
      "timestamp": "2026-03-14T09:30:00",
      "confidence": 0.82,
      "is_valid": true
    }
  ]
}
```

**Example**:
```bash
curl -H "X-API-Key: teacher123" \
  "http://localhost:8000/attendance/today"
```

---

#### `GET /attendance/range`
**Get attendance records for a date range**

**Role**: Teacher  
**Parameters**:
- `start_date` (string, optional): Start date (YYYY-MM-DD)
- `end_date` (string, optional): End date (YYYY-MM-DD)
- `user_id` (string, optional): Filter by user

**Response**: Array of attendance records (same as `/attendance/today`)

**Example**:
```bash
curl -H "X-API-Key: teacher123" \
  "http://localhost:8000/attendance/range?start_date=2026-03-01&end_date=2026-03-14"
```

---

#### `GET /attendance/export-excel` ⭐ **NEW**
**Export attendance records to Excel file**

**Role**: Teacher  
**Parameters**:
- `start_date` (string, optional): Start date (YYYY-MM-DD)
- `end_date` (string, optional): End date (YYYY-MM-DD)
- `user_id` (string, optional): Filter by user

**Response**: Excel file download

**Features**:
- Formatted headers with colors
- Date/time columns
- User information
- Confidence scores
- Valid/invalid status
- Summary row with total records

**Example**:
```bash
curl -H "X-API-Key: teacher123" \
  "http://localhost:8000/attendance/export-excel?start_date=2026-03-01&end_date=2026-03-14" \
  -o attendance_report.xlsx
```

---

### 4️⃣ Embedding Update Endpoints ⭐ **NEW**

#### `POST /update-embedding/{user_id}`
**Update user's embedding from high-confidence recognition**

**Role**: Teacher  
**Features**:
- Rate-limited: Max 1 update per 24 hours (default)
- Optional frequent update override
- Automatic centroid recalculation
- Top-50 gallery maintenance

**Parameters**:
- `user_id` (path, required): User to update
- `file` (file, required): High-confidence face image
- `similarity` (float, body): Recognition confidence (0-1)
- `allow_frequent_updates` (boolean, optional): Skip rate limit (default: false)

**Request Body**:
```json
{
  "similarity": 0.85,
  "allow_frequent_updates": false
}
```

**Response (Success)**:
```json
{
  "status": "success",
  "message": "Embedding updated for John Doe",
  "new_avg_quality": 0.856,
  "new_embedding_count": 6
}
```

**Response (Rate Limited)**:
```json
{
  "status": "rate_limited",
  "message": "Update rate-limited. Next update available in 18.5 hours",
  "updated": false,
  "hours_until_next_update": 18.5
}
```

**Example**:
```bash
curl -X POST -H "X-API-Key: teacher123" \
  -H "Content-Type: application/json" \
  -F "file=@high_confidence_face.jpg" \
  -d '{"similarity": 0.85, "allow_frequent_updates": false}' \
  http://localhost:8000/update-embedding/john_doe
```

**Use Cases**:
- Improve recognition accuracy over time
- Add new faces as students age
- Update after major appearance changes
- Enhance gallery quality with high-confidence captures

---

### 5️⃣ User Management Endpoints

#### `GET /users/`
**List all registered users**

**Role**: Teacher  
**Response**:
```json
{
  "status": "success",
  "users": [
    {
      "user_id": "john_doe",
      "name": "John Doe",
      "roll_no": "CSE001",
      "email": "john@example.com",
      "embedding_count": 5,
      "avg_quality": 0.85,
      "created_at": "2026-03-14T10:30:00",
      "gallery_size": 5
    }
  ]
}
```

---

#### `GET /user/{user_id}`
**Get specific user profile**

**Role**: Teacher  
**Response**: Single user object (as above)

---

#### `GET /user/gallery/{user_id}`
**Get user's embedding gallery**

**Role**: Teacher  
**Response**:
```json
{
  "status": "success",
  "gallery": [
    {
      "index": 0,
      "quality_score": 0.92,
      "embedding_size": 512
    }
  ]
}
```

---

### 6️⃣ Statistics & Admin Endpoints

#### `GET /attendance/stats`
**Get overall attendance statistics**

**Role**: Teacher  
**Response**:
```json
{
  "status": "success",
  "stats": {
    "total_records": 245,
    "unique_users": 15,
    "total_registered": 20,
    "avg_attendance_per_user": 16.33,
    "database_size": 20,
    "timestamp": "2026-03-14T14:30:00"
  }
}
```

---

#### `GET /admin/fraud-alerts`
**Get fraud/duplicate entry alerts**

**Role**: Admin  
**Parameters**:
- `user_id` (string, optional): Filter by user
- `days` (int, optional): Last N days (default: 7)

**Response**:
```json
{
  "status": "success",
  "alerts": [
    {
      "id": 1,
      "user_id": "john_doe",
      "alert_type": "DUPLICATE_ENTRY",
      "timestamp": "2026-03-14T14:30:00",
      "details": "Duplicate entry within 5 minutes (confidence: 0.82)"
    }
  ]
}
```

---

#### `GET /admin/user-stats/{user_id}`
**Get detailed user statistics**

**Role**: Admin  
**Response**:
```json
{
  "status": "success",
  "stats": {
    "user_id": "john_doe",
    "total_entries": 12,
    "avg_confidence": 0.823,
    "today_entries": 1,
    "fraud_alerts": 0
  }
}
```

---

### 7️⃣ Utility Endpoints

#### `POST /health/`
**Health check (no authentication required)**

**Response**:
```json
{
  "status": "healthy",
  "ml_engine": "ready"
}
```

---

## 🔒 Error Responses

All errors follow this format:

```json
{
  "detail": "Error description"
}
```

### Common Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 400 | Bad request (invalid parameters) |
| 401 | Unauthorized (missing/invalid API key) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not found (user/resource doesn't exist) |
| 413 | Payload too large (file exceeds limit) |
| 500 | Server error |

---

## 🧪 Testing with Swagger UI

Interactive API documentation is available at:

```
http://localhost:8000/docs
```

Features:
- Try endpoints directly
- View request/response formats
- Copy curl commands
- Inspect schema

---

## 📦 Request/Response Examples

### Complete Registration Example

```bash
# Step 1: Prepare images
ls -la face_*.jpg

# Step 2: Register user
curl -X POST -H "X-API-Key: student123" \
  -F "name=John Doe" \
  -F "roll_no=CSE001" \
  -F "email=john@example.com" \
  -F "files=@face_1.jpg" \
  -F "files=@face_2.jpg" \
  -F "files=@face_3.jpg" \
  http://localhost:8000/register/
```

### Complete Attendance Workflow

```bash
# Step 1: Record video in class
# Step 2: Recognize and auto-log attendance
curl -X POST -H "X-API-Key: teacher123" \
  -F "file=@class_recording.mp4" \
  "http://localhost:8000/recognize-video/?auto_attend=true&sample_fps=2" \
  > recognition_results.json

# Step 3: Export attendance to Excel
curl -H "X-API-Key: teacher123" \
  "http://localhost:8000/attendance/export-excel?start_date=2026-03-14" \
  -o attendance_report.xlsx
```

---

## ⚙️ Configuration

See `.env.example` for all available settings:

```bash
# Server
SERVER_HOST=0.0.0.0
SERVER_PORT=8000

# API Keys
ADMIN_API_KEY=admin123
TEACHER_API_KEY=teacher123
STUDENT_API_KEY=student123

# Recognition
RECOGNITION_THRESHOLD=0.45

# File uploads
MAX_IMAGE_BYTES=15728640  # 15 MB
MAX_VIDEO_BYTES=104857600  # 100 MB
MAX_VIDEO_DURATION_SEC=600  # 10 minutes

# Embedding updates
ENABLE_AUTO_UPDATE_EMBEDDINGS=true
EMBEDDING_UPDATE_MIN_CONFIDENCE=0.5
EMBEDDING_UPDATE_FREQUENCY_HOURS=24
```

---

## 📞 Support

For API issues:
1. Check `/docs` (Swagger UI)
2. Review error messages
3. Check `.env` configuration
4. Review backend logs

---

**Version**: 1.0.0  
**Last Updated**: March 2026  
**Status**: Production Ready ✅
