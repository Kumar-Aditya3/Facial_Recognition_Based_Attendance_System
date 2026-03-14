# Facial Recognition Based Attendance System


This repository contains the backend, mobile app, and the Windows control center build assets for a local-first face recognition attendance system. It does not contain the Buffalo L model from insightface due to GitHub limitations and they must be downloaded by the user separately to make the model compile and run properly.


## What It Does
- Registers users from multiple face images
- Recognizes faces from photos or video
- Logs attendance with deduplication
- Exposes a FastAPI backend used by the desktop UI and mobile app

## Core Components
- `face-attendance-backend/`: FastAPI backend + core engine
- `face-attendance-app/`: Flutter mobile app
- `buildspec/` and `source_code/`: EXE build inputs (see project root)

## Key Files
- Backend config: `face-attendance-backend/.env.example`
- Backend deps: `face-attendance-backend/requirements.txt`
- App config: `face-attendance-app/.env.example`

## Quick Start (Backend)
1. `cd face-attendance-backend`
2. `python -m venv venv`
3. `venv\Scripts\activate`
4. `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and set keys/paths
6. `python api/main.py`

## Quick Start (App)
1. `cd face-attendance-app`
2. `flutter pub get`
3. `flutter build apk --release`

## Deployment Notes
- Buffalo model is required and not stored in GitHub.
- `users_db.pkl` and `attendance.db` are local runtime files and should not be committed.
- The Windows EXE expects `app_source/` and `python_runtime/` next to it.
- Optional Tailscale support allows secure admin access without public hosting.

## Architecture and System Detail
FaceProcessorControlCenter is a local-first face recognition attendance system built for classrooms and small institutions. It provides a Windows desktop control center, a FastAPI backend for recognition and attendance logging, and a Flutter mobile app for registration and attendance capture. The system is designed to run offline or on a local network without requiring cloud services, while still supporting optional remote access via Tailscale.

### High-Level Architecture
- Desktop Control Center (EXE): Launches and manages the backend, exposes configuration settings, and provides a local attendance dashboard. It is packaged with PyInstaller but expects a fixed repo-root layout with app_source and python_runtime alongside the exe.
- Backend API (FastAPI): Handles image/video recognition, user management, and attendance logging. It exposes HTTP endpoints consumed by the desktop UI and the Flutter app.
- Core Engine: Implements face embedding management, vector matching, attendance deduplication, and fraud alerts.
- Storage Layer: Uses SQLite for attendance and fraud logs, and a pickle-based vector store for embeddings. Excel export/logging is supported for reporting and auditability.
- Mobile App (Flutter): Provides registration and attendance capture from phones and uses the same backend endpoints.

### Execution Flow (End-to-End)
1. Desktop EXE starts and reads .env to configure paths and API keys.
2. The backend is launched via the bundled Python runtime and exposes FastAPI endpoints.
3. Users register via the mobile app or admin tools by uploading multiple face images.
4. The system computes embeddings, stores top-quality samples, and builds a centroid per user.
5. Attendance scanning sends images or video frames to the backend for recognition.
6. If a match is found, attendance is logged with deduplication (anti-repeat within 5 minutes).
7. High-confidence attendance events can optionally update the user gallery to improve accuracy over time.
8. Attendance logs are recorded in SQLite and appended to an Excel file for reporting.

### Core Components
- Desktop Launcher: A Tkinter UI that manages runtime configuration, launches the backend, and displays attendance dashboards.
- Recognition Pipeline: Uses InsightFace for detection and embedding generation. The main face is selected per image, and embeddings are normalized.
- VectorDB: Maintains per-user embedding galleries and a centroid for fast matching. Stores data in users_db.pkl.
- Attendance Manager: Writes attendance_logs and fraud_alerts tables to SQLite and performs deduplication.
- Excel Logger/Exporter: Adds each attendance record to a workbook and supports download/export in the backend.

### Libraries and Their Uses
- FastAPI: Web API framework for backend endpoints.
- Uvicorn: ASGI server used to host FastAPI.
- InsightFace: Face detection and embedding extraction (buffalo_l model).
- OpenCV (opencv-python): Image processing, video capture, frame sampling.
- NumPy: Vector normalization and similarity calculations.
- Pillow: Image decoding and EXIF normalization.
- SQLite3: Local storage for attendance/fraud logs.
- openpyxl: Excel output for attendance logs and exports.
- Requests: Desktop launcher and classroom monitor HTTP calls.
- Flutter/Dart: Mobile client UI and device camera integration.

### Data and Storage
- users_db.pkl: Pickle file containing user metadata, embedding gallery, and centroid per user.
- attendance.db: SQLite database with attendance_logs and fraud_alerts tables.
- attendance_logs.xlsx: Excel workbook for flat reporting (optional path configurable by env).

### Security and Access Control
- Role-based API keys (student/teacher/admin).
- Student keys can be mapped to a specific user_id for limited access.
- Auth can be disabled for local development.
- No cloud dependencies are required; deployment is local by default.

### Deployment and Packaging Model
- Windows EXE is built with PyInstaller. The EXE packages the launcher UI but still relies on the repo-root layout and the portable python_runtime directory.
- The Buffalo model is intentionally not packaged due to size and is provided separately.
- Flutter app builds into an APK for Android devices and connects to the backend over local network.

### What This Project Does Differently
- Local-first, offline-capable design with no mandatory cloud service.
- Portable runtime approach: a packaged GUI exe that orchestrates a Python backend without requiring Python on the target machine.
- Hybrid storage model: vector embeddings in a lightweight pickle file, attendance in SQLite, and optional Excel logs for easy auditing.
- Adaptive recognition: high-confidence attendance events can feed new embeddings back into the gallery to improve accuracy over time.
- Operational simplicity: a single Windows UI for configuration, logs, and health checks without external infrastructure.

### Operational Notes
- Keep the exe root layout unchanged: app_source and python_runtime must sit beside the exe.
- If concurrency occurs (multiple processes writing users_db.pkl), a lock file is used to prevent write collisions.
- Environment variables are the single source of configuration for backend paths and thresholds.

### Tailscale Remote Access and Security
Tailscale enables secure remote access to the backend without exposing the server to the public internet. It creates a private, encrypted mesh network between admin devices and the server, allowing admins to reach the backend from anywhere while keeping the deployment local-first.

Small-scale deployments benefit from Tailscale because it removes the need for public hosting, DNS, or firewall port forwarding. The backend can run on a local LAN, while admins use Tailscale IPs or MagicDNS hostnames to connect securely.

Security features include end-to-end encryption, device authentication, key rotation, ACL-based access control, and optional device posture checks. These controls reduce exposure compared to public IP access and align with the project offline-first design.

With Tailscale, the system can operate without a traditional internet deployment. The backend remains on-premises; remote access is provided through the Tailscale overlay network rather than a public endpoint.
#   F a c i a l _ R e c o g n i t i o n _ B a s e d _ A t t e n d a n c e _ S y s t e m 
 
 
