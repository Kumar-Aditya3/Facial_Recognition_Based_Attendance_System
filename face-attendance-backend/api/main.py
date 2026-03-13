from contextlib import asynccontextmanager
from datetime import datetime
from enum import IntEnum
from io import BytesIO
import os
import tempfile
import traceback
import time
import threading
from typing import Any, Dict, List, Optional, Set, Tuple

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from core_engine.attendance import AttendanceManager
from core_engine.vector_db import VectorDB

# Global Components
ml_models: Dict[str, Any] = {}
db: Optional[VectorDB] = None
attendance: Optional[AttendanceManager] = None

_EMBEDDING_CACHE: Dict[str, Tuple[float, np.ndarray, float, float]] = {}
_EMBEDDING_CACHE_LOCK = threading.Lock()


# --- Optional fake face engine (for tests) ---
class _FakeFace:
    def __init__(self):
        # bbox format matches InsightFace: [x1, y1, x2, y2]
        self.bbox = np.array([10, 10, 110, 110], dtype=np.float32)
        # Non-zero embedding (512-d)
        self.embedding = np.ones((512,), dtype=np.float32)


class _FakeFaceEngine:
    def prepare(self, *args, **kwargs):
        return None

    def get(self, img):
        # Always return exactly one face
        return [_FakeFace()]


# --- API models ---
class TopCandidate(BaseModel):
    user_id: str
    name: str
    score: float


class RecognitionResponse(BaseModel):
    status: str
    user: Optional[str] = None
    similarity: float = 0.0
    is_match: bool = False
    message: Optional[str] = None
    top_candidates: List[TopCandidate] = Field(default_factory=list)


class AutoAttendRequest(BaseModel):
    user_id: str
    similarity: float = 0.0


class AutoAttendResponse(BaseModel):
    status: str
    logged: bool
    message: str
    user: str
    timestamp: str
    is_valid: bool
    similarity: float


class VideoMatch(BaseModel):
    timestamp_sec: float
    user_id: Optional[str] = None
    similarity: float
    is_match: bool


class AttendanceLogResult(BaseModel):
    timestamp_sec: float
    user_id: str
    logged: bool
    message: str
    similarity: float


class VideoSummary(BaseModel):
    duration_sec: float
    total_frames: int
    fps: float
    sampled_frames: int
    processed_frames: int
    faces_detected: int
    matches_found: int


class VideoRecognitionResponse(BaseModel):
    status: str
    video_summary: VideoSummary
    matches: List[VideoMatch]
    attendance_logged: List[AttendanceLogResult] = Field(default_factory=list)


def _fail(message: str, exc: Exception) -> HTTPException:
    error_msg = f"{message}: {str(exc)}"
    print(f"{error_msg}\n{traceback.format_exc()}")
    return HTTPException(status_code=500, detail=error_msg)


def _success_list(payload_key: str, items: List[Any], **extra: Any) -> Dict[str, Any]:
    response = {"status": "success", "count": len(items), payload_key: items}
    response.update(extra)
    return response


def _require_user(user_id: str) -> Dict[str, Any]:
    assert db is not None
    user = db.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
    return user


def _high_confidence_threshold() -> float:
    raw = os.getenv("HIGH_CONFIDENCE_THRESHOLD", "0.75").strip()
    try:
        value = float(raw)
    except ValueError:
        value = 0.75
    return min(0.99, max(0.0, value))


def _embedding_cache_ttl() -> float:
    raw = os.getenv("EMBEDDING_CACHE_TTL_SEC", "10").strip()
    try:
        value = float(raw)
    except ValueError:
        value = 10.0
    return max(0.5, value)


def _cache_embedding(user_id: str, embedding: np.ndarray, quality: float, similarity: float) -> None:
    if not user_id or embedding is None:
        return
    now = time.time()
    with _EMBEDDING_CACHE_LOCK:
        _EMBEDDING_CACHE[user_id] = (now, embedding, quality, similarity)
        if len(_EMBEDDING_CACHE) > 200:
            cutoff = now - _embedding_cache_ttl()
            for key, (ts, _, __, ___) in list(_EMBEDDING_CACHE.items()):
                if ts < cutoff:
                    _EMBEDDING_CACHE.pop(key, None)


def _consume_cached_embedding(user_id: str) -> Optional[Tuple[np.ndarray, float, float]]:
    if not user_id:
        return None
    ttl = _embedding_cache_ttl()
    now = time.time()
    with _EMBEDDING_CACHE_LOCK:
        entry = _EMBEDDING_CACHE.get(user_id)
        if not entry:
            return None
        ts, embedding, quality, similarity = entry
        if now - ts > ttl:
            _EMBEDDING_CACHE.pop(user_id, None)
            return None
        _EMBEDDING_CACHE.pop(user_id, None)
        return embedding, quality, similarity


def _should_update_embedding(similarity: float) -> bool:
    return float(similarity) >= _high_confidence_threshold()


def _update_user_embedding_if_high_conf(
    user_id: str,
    embedding: Optional[np.ndarray],
    quality: Optional[float],
    similarity: float,
) -> bool:
    if embedding is None or quality is None:
        return False
    if not _should_update_embedding(similarity):
        return False
    assert db is not None
    result = db.update_embedding_from_recognition(
        user_id,
        embedding,
        float(similarity),
        allow_frequent_updates=True,
    )
    return bool(result.get("updated"))


def _init_face_engine():
    engine_mode = os.getenv("FACE_ENGINE_MODE", "").strip().lower()
    if engine_mode == "fake":
        engine = _FakeFaceEngine()
        print("Using FAKE face engine (FACE_ENGINE_MODE=fake)")
        return engine

    from insightface.app import FaceAnalysis

    providers_raw = os.getenv("FACE_ENGINE_PROVIDERS", "CPUExecutionProvider")
    providers = [provider.strip() for provider in providers_raw.split(",") if provider.strip()]
    if not providers:
        providers = ["CPUExecutionProvider"]
    model_root = os.getenv("FACE_ENGINE_MODEL_ROOT", "").strip() or None
    if model_root:
        model_root = os.path.abspath(model_root)

    det_size = max(640, int(os.getenv("FACE_ENGINE_DET_SIZE", "960")))
    try:
        det_thresh = float(os.getenv("FACE_ENGINE_DET_THRESH", "0.35"))
    except ValueError:
        det_thresh = 0.35
    det_thresh = min(0.9, max(0.1, det_thresh))

    def _build_engine(selected_providers: List[str]):
        if model_root:
            print(f"Using face model root: {model_root}")
            engine = FaceAnalysis(name="buffalo_l", root=model_root, providers=selected_providers)
        else:
            engine = FaceAnalysis(name="buffalo_l", providers=selected_providers)
        engine.prepare(ctx_id=0, det_size=(det_size, det_size), det_thresh=det_thresh)
        return engine

    try:
        print(f"Starting face engine with providers: {providers}")
        return _build_engine(providers)
    except Exception as exc:
        if providers != ["CPUExecutionProvider"]:
            print(
                "Face engine init failed with configured providers; retrying CPU only: "
                f"{exc}"
            )
            return _build_engine(["CPUExecutionProvider"])
        raise


def ensure_initialized():
    global db, attendance

    if "face_engine" not in ml_models:
        ml_models["face_engine"] = _init_face_engine()

    if db is None:
        db_path = os.getenv("USERS_DB_PATH", "users_db.pkl")
        db = VectorDB(storage_path=db_path)

    if attendance is None:
        attendance_db_path = os.getenv("ATTENDANCE_DB_PATH", "attendance.db")
        attendance = AttendanceManager(db_name=attendance_db_path)


def shutdown_components():
    global db, attendance
    if attendance is not None:
        attendance.close()
    attendance = None
    db = None
    ml_models.clear()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing AI Engine and storage...")
    ensure_initialized()
    yield
    print("Shutting down...")
    shutdown_components()


app = FastAPI(lifespan=lifespan, title="Face Recognition API")


# Add CORS middleware for cloud frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (for classroom local network)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Add custom middleware to ensure CORS headers are always set
class CORSHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key"
        response.headers["Access-Control-Allow-Credentials"] = "true"
        return response


app.add_middleware(CORSHeadersMiddleware)


# --- Auth (3 levels: student/teacher/admin) ---
# Configure API keys via environment variables (comma-separated values allowed):
#   STUDENT_API_KEYS=studentkey1,studentkey2
#   TEACHER_API_KEYS=teacherkey
#   ADMIN_API_KEYS=adminkey
# If none of these are set, auth is disabled (backwards compatible for local dev).


class Role(IntEnum):
    student = 1
    teacher = 2
    admin = 3


def _parse_keys(env_name: str) -> Set[str]:
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return set()
    return {k.strip() for k in raw.split(",") if k.strip()}


def _parse_student_key_map(env_name: str) -> dict:
    """Parse a mapping of student API keys to user_ids.

    Format (comma-separated):
      key1:john_doe,key2:jane_doe
    """
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return {}

    mapping = {}
    for item in raw.split(","):
        item = item.strip()
        if not item or ":" not in item:
            continue
        k, uid = item.split(":", 1)
        k = k.strip()
        uid = uid.strip()
        if k and uid:
            mapping[k] = uid
    return mapping


_STUDENT_KEY_TO_USER = _parse_student_key_map("STUDENT_API_KEY_MAP")
_STUDENT_KEYS = _parse_keys("STUDENT_API_KEYS") | set(_STUDENT_KEY_TO_USER.keys())
_TEACHER_KEYS = _parse_keys("TEACHER_API_KEYS")
_ADMIN_KEYS = _parse_keys("ADMIN_API_KEYS")
_AUTH_ENABLED = bool(_STUDENT_KEYS or _TEACHER_KEYS or _ADMIN_KEYS)


async def get_role(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> Role:
    if not _AUTH_ENABLED:
        # Dev mode: no auth required.
        return Role.admin

    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key")

    if x_api_key in _ADMIN_KEYS:
        return Role.admin
    if x_api_key in _TEACHER_KEYS:
        return Role.teacher
    if x_api_key in _STUDENT_KEYS:
        return Role.student

    raise HTTPException(status_code=403, detail="Invalid API key")


async def get_student_user_id(
    role: Role = Depends(get_role),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
) -> str:
    """Resolve which student user_id a STUDENT key is allowed to access."""
    if not _AUTH_ENABLED:
        raise HTTPException(status_code=400, detail="Student mapping not enabled (auth disabled)")

    if role != Role.student:
        raise HTTPException(status_code=403, detail="Not a student key")

    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key")

    user_id = _STUDENT_KEY_TO_USER.get(x_api_key)
    if not user_id:
        raise HTTPException(
            status_code=403,
            detail="Student key not mapped to a user. Set STUDENT_API_KEY_MAP=key:user_id",
        )

    return user_id


def require_min_role(min_role: Role):
    async def _dep(role: Role = Depends(get_role)) -> Role:
        if role < min_role:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return role

    return _dep


class UserProfile(BaseModel):
    user_id: str
    name: str
    roll_no: Optional[str] = None
    email: Optional[str] = None
    embedding_count: int
    avg_quality: float
    created_at: str
    gallery_size: int


class UserDetailsUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    roll_no: Optional[str] = Field(default=None, max_length=64)
    email: Optional[str] = Field(default=None, max_length=254)


def _face_engine():
    ensure_initialized()
    return ml_models["face_engine"]


def calculate_quality(img, face):
    """Clean & Filter: Laplacian Variance for Sharpness * Bbox Area."""
    if img is None or face is None:
        return 0

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    x1, y1, x2, y2 = face.bbox.astype(int)
    face_roi = gray[max(0, y1):y2, max(0, x1):x2]

    if face_roi.size == 0:
        return 0

    sharpness = cv2.Laplacian(face_roi, cv2.CV_64F).var()
    area = (x2 - x1) * (y2 - y1)
    return sharpness * area


def _resize_if_needed(img: np.ndarray) -> np.ndarray:
    height, width = img.shape[:2]
    longest_side = max(height, width)
    if longest_side <= MAX_IMAGE_DIMENSION:
        return img

    scale = MAX_IMAGE_DIMENSION / float(longest_side)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return cv2.resize(img, new_size, interpolation=cv2.INTER_AREA)


def _normalize_cv_image(img: np.ndarray | None) -> np.ndarray | None:
    if img is None or not hasattr(img, "shape"):
        return None

    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    elif img.ndim != 3 or img.shape[2] != 3:
        return None

    return np.ascontiguousarray(_resize_if_needed(img))


async def process_image(file: UploadFile):
    contents = await file.read()
    if not contents:
        return None
    max_image_bytes = int(os.getenv("MAX_IMAGE_BYTES", str(15 * 1024 * 1024)))
    if max_image_bytes > 0 and len(contents) > max_image_bytes:
        raise HTTPException(status_code=413, detail=f"Image too large. Max {max_image_bytes // (1024 * 1024)} MB")

    # Normalize uploads through PIL first so EXIF orientation, color mode, and
    # channel count are consistent before images reach the face engine.
    try:
        with Image.open(BytesIO(contents)) as image:
            normalized = ImageOps.exif_transpose(image)
            if normalized.mode != "RGB":
                normalized = normalized.convert("RGB")
            pil_array = np.array(normalized, dtype=np.uint8)
            return _normalize_cv_image(cv2.cvtColor(pil_array, cv2.COLOR_RGB2BGR))
    except (UnidentifiedImageError, OSError, ValueError):
        pass

    nparr = np.frombuffer(contents, np.uint8)
    return _normalize_cv_image(cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED))


def _select_main_face(faces):
    """Select the largest face in an image."""
    if not faces:
        return None
    return sorted(
        faces,
        key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]),
        reverse=True,
    )[0]


def find_main_face_any_orientation(img):
    """Try rotations to handle images captured in landscape/portrait with EXIF ignored by OpenCV.

    Returns: (normalized_img, main_face) or (img, None)
    """
    if img is None:
        return None, None

    def _scaled_variants(candidate: np.ndarray):
        yield candidate

        height, width = candidate.shape[:2]
        max_side = max(height, width)
        for target_side in (1600, 1280, 960, 720):
            if max_side == target_side:
                continue
            scale = target_side / max_side
            resized = cv2.resize(candidate, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            yield resized

        # Retry on tighter center crops for close-up selfies that sometimes miss
        # in packaged runtime environments despite decoding correctly.
        for crop_ratio in (0.9, 0.8):
            crop_h = int(height * crop_ratio)
            crop_w = int(width * crop_ratio)
            if crop_h <= 0 or crop_w <= 0:
                continue
            start_y = max(0, (height - crop_h) // 2)
            start_x = max(0, (width - crop_w) // 2)
            cropped = candidate[start_y : start_y + crop_h, start_x : start_x + crop_w]
            if cropped.size:
                yield cropped

    rotations = [
        img,
        cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
        cv2.rotate(img, cv2.ROTATE_180),
        cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE),
    ]

    best = (img, None)
    best_area = -1

    for rotated in rotations:
        if rotated is None or not hasattr(rotated, "shape"):
            continue
        for candidate in _scaled_variants(rotated):
            if candidate is None or not hasattr(candidate, "shape"):
                continue
            try:
                faces = _face_engine().get(candidate)
            except Exception as exc:
                print(f"Skipping invalid face candidate: {exc}")
                continue
            main = _select_main_face(faces)
            if main is None:
                continue
            x1, y1, x2, y2 = main.bbox.astype(int)
            area = (x2 - x1) * (y2 - y1)
            if area > best_area:
                best_area = area
                best = (candidate, main)

    return best


def recognize_frame_with_embedding(
    frame: np.ndarray, threshold: float = 0.45
) -> Tuple[RecognitionResponse, Optional[np.ndarray], Optional[float]]:
    if frame is None:
        return (
            RecognitionResponse(
                status="unknown",
                similarity=0.0,
                is_match=False,
                message="Invalid image format",
            ),
            None,
            None,
        )

    normalized_img, query_face = find_main_face_any_orientation(frame)
    if query_face is None:
        return (
            RecognitionResponse(
                status="unknown",
                similarity=0.0,
                is_match=False,
                message="No face detected in image",
            ),
            None,
            None,
        )

    quality = calculate_quality(normalized_img, query_face)

    assert db is not None
    user_id, similarity, is_match = db.search(query_face.embedding, threshold=threshold)
    similarity = round(float(similarity), 4)

    if is_match:
        return (
            RecognitionResponse(
                status="success",
                user=user_id,
                similarity=similarity,
                is_match=True,
                message="Match found",
            ),
            query_face.embedding,
            quality,
        )

    top_matches = db.search_top_k(query_face.embedding, k=5)
    candidates = [
        TopCandidate(user_id=m[0], name=m[1], score=round(m[2], 4))
        for m in top_matches
    ]
    return (
        RecognitionResponse(
            status="unknown",
            similarity=similarity,
            is_match=False,
            message="No confident match",
            top_candidates=candidates,
        ),
        query_face.embedding,
        quality,
    )


def recognize_frame(frame: np.ndarray, threshold: float = 0.45) -> RecognitionResponse:
    response, _, _ = recognize_frame_with_embedding(frame, threshold=threshold)
    return response


def recognize_image(img: np.ndarray, threshold: float = 0.45) -> RecognitionResponse:
    return recognize_frame(img, threshold=threshold)


def _build_attendance_log_result(
    user: Dict[str, Any],
    user_id: str,
    similarity: float,
    timestamp_sec: float,
    is_valid: bool,
) -> AttendanceLogResult:
    return AttendanceLogResult(
        timestamp_sec=timestamp_sec,
        user_id=user_id,
        logged=is_valid,
        message=(
            f"Attendance logged for {user['name']}"
            if is_valid
            else f"Duplicate entry for {user['name']}"
        ),
        similarity=similarity,
    )


def _sampling_stride(video_fps: float, sample_fps: float) -> int:
    if video_fps <= 0:
        video_fps = 30.0
    if sample_fps <= 0:
        sample_fps = 1.0
    stride = int(round(video_fps / sample_fps))
    return max(stride, 1)


def process_video_stream(
    video_path: str,
    threshold: float,
    sample_fps: float,
    max_frames: int,
    auto_attend: bool,
) -> VideoRecognitionResponse:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail="Could not open video file")

    video_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration_sec = float(total_frames / video_fps) if video_fps > 0 else 0.0
    stride = _sampling_stride(video_fps, sample_fps)

    frame_idx = -1
    sampled_frames = 0
    processed_frames = 0
    faces_detected = 0
    matches_found = 0
    matches: List[VideoMatch] = []
    attendance_logged: List[AttendanceLogResult] = []

    try:
        while processed_frames < max_frames:
            ok, frame = cap.read()
            if not ok:
                break

            frame_idx += 1
            if frame_idx % stride != 0:
                continue

            sampled_frames += 1
            processed_frames += 1

            rec, rec_embedding, rec_quality = recognize_frame_with_embedding(frame, threshold=threshold)
            timestamp_sec = round(frame_idx / (video_fps if video_fps > 0 else 30.0), 3)

            if rec.status != "unknown":
                faces_detected += 1
                if rec.is_match and rec.user:
                    matches_found += 1

            matches.append(
                VideoMatch(
                    timestamp_sec=timestamp_sec,
                    user_id=rec.user,
                    similarity=rec.similarity,
                    is_match=rec.is_match,
                )
            )

            if auto_attend and rec.is_match and rec.user:
                assert attendance is not None
                assert db is not None
                user = db.get_user(rec.user)
                if user:
                    log_result = attendance.log_presence(rec.user, rec.similarity)
                    is_valid = bool(log_result.get("is_valid"))
                    attendance_logged.append(_build_attendance_log_result(user, rec.user, rec.similarity, timestamp_sec, is_valid))
                    if is_valid:
                        _update_user_embedding_if_high_conf(
                            rec.user,
                            rec_embedding,
                            rec_quality,
                            rec.similarity,
                        )
    finally:
        cap.release()

    summary = VideoSummary(
        duration_sec=round(duration_sec, 3),
        total_frames=total_frames,
        fps=round(video_fps, 3),
        sampled_frames=sampled_frames,
        processed_frames=processed_frames,
        faces_detected=faces_detected,
        matches_found=matches_found,
    )

    return VideoRecognitionResponse(
        status="success",
        video_summary=summary,
        matches=matches,
        attendance_logged=attendance_logged,
    )


MAX_VIDEO_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_VIDEO_DURATION_SEC = 600.0  # 10 minutes
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".avi", ".mkv"}
MAX_IMAGE_DIMENSION = 1920


@app.post("/register/", dependencies=[Depends(require_min_role(Role.student))])
async def register_user(
    name: str,
    files: List[UploadFile] = File(...),
    roll_no: Optional[str] = Query(default=None),
    email: Optional[str] = Query(default=None),
):
    """Registration: Upload multiple images to build the mean gallery (top 50 by quality)."""
    ensure_initialized()
    processed_data = []
    diagnostics = []

    try:
        for file in files:
            file_info = {
                "filename": file.filename or "upload",
                "content_type": file.content_type or "unknown",
            }
            img = await process_image(file)
            if img is None:
                file_info["status"] = "decode_failed"
                diagnostics.append(file_info)
                continue

            file_info["shape"] = list(img.shape)
            normalized_img, main_face = find_main_face_any_orientation(img)

            if main_face is None:
                file_info["status"] = "no_face_detected"
                diagnostics.append(file_info)
                continue

            quality = calculate_quality(normalized_img, main_face)
            processed_data.append((main_face.embedding, quality))
            file_info["status"] = "face_detected"
            file_info["quality"] = round(float(quality), 4)
            diagnostics.append(file_info)

        if not processed_data:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "No faces detected in uploads.",
                    "diagnostics": diagnostics,
                },
            )

        assert db is not None
        user_id = db.add_user_multiple(processed_data, name, roll_no=roll_no, email=email)
        user = db.get_user(user_id)
        return {
            "status": "success",
            "message": f"Registered {name} with {len(processed_data)} samples.",
            "user_id": user_id,
            "user_profile": user,
            "diagnostics": diagnostics,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise _fail("Registration failed", e)


@app.post("/recognize/", dependencies=[Depends(require_min_role(Role.teacher))], response_model=RecognitionResponse)
async def recognize_face(file: UploadFile = File(...), threshold: Optional[float] = Query(default=0.45, ge=0.0, le=1.0)):
    """Photo recognition against registered user centroids."""
    ensure_initialized()
    try:
        img = await process_image(file)
        response, embedding, quality = recognize_frame_with_embedding(img, threshold=threshold or 0.45)
        if response.is_match and response.user and embedding is not None and quality is not None:
            _cache_embedding(response.user, embedding, float(quality), float(response.similarity))
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise _fail("Recognition failed", e)


@app.post("/recognize-video/", dependencies=[Depends(require_min_role(Role.teacher))], response_model=VideoRecognitionResponse)
async def recognize_video(
    file: UploadFile = File(...),
    threshold: float = Query(default=0.45, ge=0.0, le=1.0),
    sample_fps: float = Query(default=1.0, gt=0.0, le=30.0),
    max_frames: int = Query(default=120, ge=1, le=2000),
    auto_attend: bool = Query(default=False),
):
    """Upload a video and run sampled frame recognition.

    Optional auto_attend=true logs matched users using the same dedupe rules.
    """
    ensure_initialized()

    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format: {suffix or 'unknown'}. Allowed: {sorted(ALLOWED_VIDEO_EXTENSIONS)}",
        )

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = tmp.name
        size = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_VIDEO_BYTES:
                tmp.close()
                os.unlink(tmp_path)
                raise HTTPException(status_code=413, detail=f"Video too large. Max {MAX_VIDEO_BYTES // (1024 * 1024)} MB")
            tmp.write(chunk)

    try:
        # Quick duration pre-check before full processing.
        cap = cv2.VideoCapture(tmp_path)
        if not cap.isOpened():
            raise HTTPException(status_code=400, detail="Could not decode uploaded video")
        video_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap.release()

        duration_sec = (total_frames / video_fps) if video_fps > 0 else 0.0
        if duration_sec > MAX_VIDEO_DURATION_SEC:
            raise HTTPException(status_code=413, detail=f"Video too long. Max {int(MAX_VIDEO_DURATION_SEC)} seconds")

        return process_video_stream(
            video_path=tmp_path,
            threshold=threshold,
            sample_fps=sample_fps,
            max_frames=max_frames,
            auto_attend=auto_attend,
        )
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


# --- User Management Endpoints ---


@app.get("/users/", dependencies=[Depends(require_min_role(Role.teacher))])
async def list_users():
    """List all registered users with statistics."""
    ensure_initialized()
    try:
        assert db is not None
        users = db.list_users()
        return _success_list("users", users)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/users/search", dependencies=[Depends(require_min_role(Role.teacher))])
async def search_users(
    roll_no: Optional[str] = Query(default=None),
    email: Optional[str] = Query(default=None),
    name: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
):
    """Search users by roll_no/email (exact) and/or name (substring)."""
    ensure_initialized()
    try:
        assert db is not None
        users = db.search_users(roll_no=roll_no, email=email, name=name, limit=limit)
        return _success_list("users", users)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/users/{user_id}", dependencies=[Depends(require_min_role(Role.teacher))])
async def get_user(user_id: str):
    """Get user profile and statistics."""
    ensure_initialized()
    try:
        user = _require_user(user_id)
        return {"status": "success", "user": user}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/users/{user_id}/details", dependencies=[Depends(require_min_role(Role.teacher))])
async def update_user_details(user_id: str, body: UserDetailsUpdate):
    """Update non-biometric user details (name/roll_no/email)."""
    ensure_initialized()
    try:
        assert db is not None
        ok = db.update_user_details(
            user_id,
            name=body.name,
            roll_no=body.roll_no,
            email=body.email,
        )
        if not ok:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
        return {"status": "success", "user": db.get_user(user_id)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/users/{user_id}/gallery", dependencies=[Depends(require_min_role(Role.admin))])
async def get_user_gallery(user_id: str):
    """Get user's embedding gallery with quality scores."""
    ensure_initialized()
    try:
        assert db is not None
        gallery = db.get_gallery(user_id)
        if gallery is None:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
        return {"status": "success", "user_id": user_id, "gallery_size": len(gallery), "gallery": gallery}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/users/{user_id}/gallery/{embedding_index}", dependencies=[Depends(require_min_role(Role.admin))])
async def delete_embedding(user_id: str, embedding_index: int):
    """Remove a specific embedding from user's gallery."""
    ensure_initialized()
    try:
        assert db is not None
        success = db.delete_embedding(user_id, embedding_index)
        if not success:
            raise HTTPException(status_code=404, detail="Embedding not found.")
        return {"status": "success", "message": f"Embedding {embedding_index} deleted for user {user_id}"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/users/{user_id}", dependencies=[Depends(require_min_role(Role.admin))])
async def delete_user(user_id: str):
    """Delete a user and all their embeddings."""
    ensure_initialized()
    try:
        assert db is not None
        success = db.delete_user(user_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
        return {"status": "success", "message": f"User {user_id} and all embeddings deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- Attendance Management Endpoints ---


@app.get("/attendance/today", dependencies=[Depends(require_min_role(Role.teacher))])
async def get_attendance_today(user_id: Optional[str] = None):
    """Get attendance logs for today."""
    ensure_initialized()
    try:
        assert attendance is not None
        logs = attendance.get_attendance_today(user_id)
        return _success_list("logs", logs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- Student self-service endpoints ---


@app.get("/attendance/me/today", dependencies=[Depends(require_min_role(Role.student))])
async def get_my_attendance_today(user_id: str = Depends(get_student_user_id)):
    """Students: get their own attendance for today (based on API key mapping)."""
    ensure_initialized()
    try:
        assert attendance is not None
        logs = attendance.get_attendance_today(user_id)
        return _success_list("logs", logs, user_id=user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/me/range", dependencies=[Depends(require_min_role(Role.student))])
async def get_my_attendance_range(
    start_date: str,
    end_date: str,
    user_id: str = Depends(get_student_user_id),
):
    """Students: get their own attendance for a date range. Format: YYYY-MM-DD"""
    ensure_initialized()
    try:
        from datetime import datetime as dt

        dt.fromisoformat(start_date)
        dt.fromisoformat(end_date)

        assert attendance is not None
        logs = attendance.get_attendance_range(start_date, end_date, user_id)
        return _success_list("logs", logs, user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format. Use YYYY-MM-DD: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/me/stats", dependencies=[Depends(require_min_role(Role.student))])
async def get_my_attendance_stats(user_id: str = Depends(get_student_user_id)):
    """Students: get their own attendance stats."""
    ensure_initialized()
    try:
        assert attendance is not None
        stats = attendance.get_user_stats(user_id)
        return {"status": "success", "user_id": user_id, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/range", dependencies=[Depends(require_min_role(Role.teacher))])
async def get_attendance_range(start_date: str, end_date: str, user_id: Optional[str] = None):
    """Get attendance logs for a date range. Format: YYYY-MM-DD"""
    ensure_initialized()
    try:
        # Validate date format
        from datetime import datetime as dt

        dt.fromisoformat(start_date)
        dt.fromisoformat(end_date)

        assert attendance is not None
        logs = attendance.get_attendance_range(start_date, end_date, user_id)
        return _success_list("logs", logs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format. Use YYYY-MM-DD: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/fraud-alerts", dependencies=[Depends(require_min_role(Role.admin))])
async def get_fraud_alerts(user_id: Optional[str] = None, days: int = 7):
    """Get fraud alerts from last N days."""
    ensure_initialized()
    try:
        assert attendance is not None
        alerts = attendance.get_fraud_alerts(user_id, days)
        return {"status": "success", "count": len(alerts), "alerts": alerts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/stats/{user_id}", dependencies=[Depends(require_min_role(Role.teacher))])
async def get_user_stats(user_id: str):
    """Get attendance statistics for a user."""
    ensure_initialized()
    try:
        assert attendance is not None
        stats = attendance.get_user_stats(user_id)
        return {"status": "success", "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/auto-attend/", dependencies=[Depends(require_min_role(Role.teacher))], response_model=AutoAttendResponse)
async def auto_attend(body: AutoAttendRequest):
    """Log attendance using user_id + similarity with duplicate protection."""
    ensure_initialized()
    try:
        assert db is not None
        assert attendance is not None
        user_id = body.user_id
        similarity = body.similarity

        user = _require_user(user_id)

        result = attendance.log_presence(user_id, similarity)
        is_valid = bool(result.get("is_valid"))

        if is_valid:
            cached = _consume_cached_embedding(user_id)
            if cached:
                embedding, quality, cached_similarity = cached
                similarity_for_update = max(float(similarity), float(cached_similarity))
                _update_user_embedding_if_high_conf(
                    user_id,
                    embedding,
                    quality,
                    similarity_for_update,
                )

        return AutoAttendResponse(
            status="success",
            logged=is_valid,
            message=(
                f"Attendance logged for {user['name']}"
                if is_valid
                else f"Duplicate entry for {user['name']}"
            ),
            user=user["name"],
            timestamp=datetime.now().isoformat(),
            is_valid=is_valid,
            similarity=similarity,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/stats", dependencies=[Depends(require_min_role(Role.teacher))])
async def get_overall_stats():
    """Get overall attendance statistics."""
    ensure_initialized()
    try:
        assert attendance is not None
        assert db is not None

        all_records = attendance.get_attendance_range(None, None)
        total_records = len(all_records) if all_records else 0
        unique_users = len(set(r.get("user_id") for r in all_records)) if all_records else 0

        all_users_data = db.list_users()
        total_registered = len(all_users_data) if all_users_data else 0

        stats = {
            "total_records": total_records,
            "unique_users": unique_users,
            "total_registered": total_registered,
            "avg_attendance_per_user": round(total_records / max(unique_users, 1), 2),
            "database_size": total_registered,
            "timestamp": datetime.now().isoformat(),
        }

        return {"status": "success", "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/attendance/export-excel", dependencies=[Depends(require_min_role(Role.teacher))])
async def export_attendance_to_excel(
    start_date: Optional[str] = Query(default=None, description="YYYY-MM-DD format"),
    end_date: Optional[str] = Query(default=None, description="YYYY-MM-DD format"),
    user_id: Optional[str] = Query(default=None),
):
    """Export attendance records to Excel file.
    
    Query Parameters:
    - start_date: Optional start date (YYYY-MM-DD)
    - end_date: Optional end date (YYYY-MM-DD)
    - user_id: Optional filter by specific user
    
    Returns: Excel file download
    """
    ensure_initialized()
    try:
        assert attendance is not None
        assert db is not None
        
        # Fetch attendance data
        records = attendance.get_attendance_range(start_date, end_date, user_id)
        
        if not records:
            raise HTTPException(status_code=404, detail="No attendance records found for the specified criteria")
        
        # Create Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance"
        
        # Define styles
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        center_align = Alignment(horizontal="center", vertical="center")
        
        # Add headers
        headers = ["Date", "Time", "User ID", "User Name", "Confidence", "Status"]
        ws.append(headers)
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align
        
        # Set column widths
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 12
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 20
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        
        # Add data rows
        for record in records:
            timestamp = record.get("timestamp", "")
            try:
                dt = datetime.fromisoformat(timestamp)
                date_str = dt.strftime("%Y-%m-%d")
                time_str = dt.strftime("%H:%M:%S")
            except:
                date_str = timestamp[:10]
                time_str = timestamp[11:19]
            
            uid = record.get("user_id", "Unknown")
            user_data = db.get_user(uid)
            user_name = user_data["name"] if user_data else "Unknown"
            confidence = record.get("confidence", 0.0)
            is_valid = "Valid" if record.get("is_valid") else "Invalid"
            
            ws.append([date_str, time_str, uid, user_name, confidence, is_valid])
        
        # Add summary at the bottom
        summary_row = len(records) + 3
        ws[f'A{summary_row}'] = "Total Records:"
        ws[f'B{summary_row}'] = len(records)
        ws[f'A{summary_row}'].font = Font(bold=True)
        
        # Save to temp file
        temp_file = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
        temp_path = temp_file.name
        temp_file.close()
        
        wb.save(temp_path)
        
        # Generate filename
        date_range = f"{start_date or 'all'}_{end_date or 'all'}"
        user_filter = f"_{user_id}" if user_id else ""
        filename = f"attendance_{date_range}{user_filter}.xlsx"
        
        return FileResponse(
            path=temp_path,
            filename=filename,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Excel export failed: {str(e)}")


class UpdateEmbeddingRequest(BaseModel):
    similarity: float = Field(..., ge=0.0, le=1.0, description="Recognition confidence (0-1)")
    allow_frequent_updates: bool = Field(default=False, description="Allow multiple updates per day")


@app.post("/update-embedding/{user_id}", dependencies=[Depends(require_min_role(Role.teacher))])
async def update_user_embedding(
    user_id: str,
    file: UploadFile = File(...),
    request: UpdateEmbeddingRequest = None,
):
    """Update user's face embedding from high-confidence recognition image.
    
    This endpoint allows updating a user's embedding gallery from a recognized face image
    when confidence is high. Updates are rate-limited to once per day by default.
    
    Body: Image file (JPEG/PNG)
    Query: similarity (float 0-1)
    """
    ensure_initialized()
    try:
        assert db is not None
        
        # Parse request body
        if request is None:
            raise HTTPException(status_code=400, detail="Request body required with similarity score")
        
        # Check user exists
        user_data = db.get_user(user_id)
        if not user_data:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found")
        
        # Process image
        img = await process_image(file)
        if img is None:
            raise HTTPException(status_code=400, detail="Invalid image format")
        
        # Find face and extract embedding
        _, query_face = find_main_face_any_orientation(img)
        if query_face is None:
            raise HTTPException(status_code=400, detail="No face detected in image")
        
        # Update embedding
        result = db.update_embedding_from_recognition(
            user_id,
            query_face.embedding,
            request.similarity,
            allow_frequent_updates=request.allow_frequent_updates
        )
        
        if result["updated"]:
            return {
                "status": "success",
                "message": result["message"],
                "new_avg_quality": result["new_avg_quality"],
                "new_embedding_count": result["new_embedding_count"]
            }
        else:
            return {
                "status": result["status"],
                "message": result["message"],
                "updated": False
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Embedding update failed: {str(e)}")


@app.post("/health/")
async def health_check():
    """Health check endpoint."""
    ensure_initialized()
    return {"status": "healthy", "ml_engine": "ready" if "face_engine" in ml_models else "not_ready"}
