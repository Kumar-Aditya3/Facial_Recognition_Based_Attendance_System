# Backend Setup Guide

## Quick Start (5 minutes)

### Step 1: Environment Setup
```bash
python -m venv venv
venv\Scripts\activate  # Windows
# OR
source venv/bin/activate  # Linux/Mac
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Download Models
Download `buffalo_l.zip` (275 MB) from:
https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip

Extract to `models/buffalo_l/`

### Step 4: Create `.env`
```
API_KEY_ADMIN=admin123
API_KEY_STUDENT=student123
```

### Step 5: Run Server
```bash
python api/main.py
```

Visit: http://localhost:8000/docs

---

## Deployment Options

### Local Testing
```bash
python api/main.py
```

### LAN Network
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
# Then connect: http://<your-ip>:8000
```

### Remote (Tailscale VPN)
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
# Connect via Tailscale IP
```

### Production (Gunicorn + Nginx)
```bash
pip install gunicorn
gunicorn api.main:app --workers 4 --bind 0.0.0.0:8000
```

---

## Testing Endpoints

### Health Check
```bash
curl -X POST http://localhost:8000/health/ \
  -H "X-API-Key: admin123"
```

### Register Student
```bash
curl -X POST "http://localhost:8000/register/?name=John%20Doe" \
  -H "X-API-Key: admin123" \
  -F "files=@photo1.jpg" \
  -F "files=@photo2.jpg"
```

### Recognize Face
```bash
curl -X POST http://localhost:8000/recognize/ \
  -H "X-API-Key: admin123" \
  -F "file=@test_photo.jpg"
```

---

## Troubleshooting

### Module Not Found Error
```bash
pip install -r requirements.txt
# Check Python version: python --version (need 3.8+)
```

### ONNX Runtime Error
```bash
# CPU version (default)
pip install onnxruntime

# GPU version (requires CUDA)
pip install onnxruntime-gpu
```

### Buffalo Model Not Loading
```bash
# Verify folder structure:
models/
  buffalo_l/
    w600k_r50.onnx
    1k3d68.onnx
    det_10g.onnx
    2d106det.onnx
    genderage.onnx
```

### Port Already in Use
```bash
# Use different port
python api/main.py --port 9000
```

---

## Performance Optimization

### For Video Processing
- Increase `sample_fps` for faster processing (trades accuracy)
- Reduce `max_frames` to process fewer frames
- Use GPU acceleration: `pip install onnxruntime-gpu`

### For Accuracy
- Increase `threshold` to 0.5-0.6 for stricter matching
- Use more registration photos (3-5 per student)
- Ensure good lighting in photos

### For Scalability
- Use Gunicorn with multiple workers: `--workers 4`
- Consider load balancing with Nginx
- Use async database operations (future enhancement)

---

## Next Steps

1. ✅ Server running locally
2. ✅ Test endpoints with `/docs`
3. 📱 Connect Flutter app to backend
4. 📊 Monitor attendance logs
5. 🚀 Deploy to production

See main README.md for detailed documentation.
