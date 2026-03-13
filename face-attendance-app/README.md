# Face Attendance Flutter App

A Flutter cross-platform mobile application for face-based student attendance tracking with real-time recognition.

## Features

-  **Face Registration**: Capture and register student faces with multiple photos
-  **Real-time Recognition**: Recognize students from live camera feed
-  **Video Processing**: Process video files for batch attendance marking
-  **Attendance Dashboard**: View attendance records by date range
-  **Admin Panel**: Manage students and monitor system status
-  **Offline Support**: Store data locally with sync when online
-  **Material Design**: Modern, intuitive UI with smooth animations

## System Requirements

### Mobile
- **Android**: 8.0+ (API 26+)
- **RAM**: 2GB minimum, 4GB+ recommended
- **Storage**: 100MB free space

### Development
- Flutter 3.0+
- Dart 3.0+
- Android SDK 26+

## Installation

### 1. Prerequisites
```bash
# Install Flutter: https://flutter.dev/docs/get-started/install
flutter doctor

# Verify setup
flutter --version
dart --version
```

### 2. Clone Repository
```bash
git clone https://github.com/yourusername/face-attendance-app.git
cd face-attendance-app
```

### 3. Install Dependencies
```bash
flutter pub get
```

### 4. Setup Backend Connection
Edit `lib/services/app_settings.dart`:
```dart
String _baseUrl = 'http://your-backend-ip:8000';
String _apiKey = 'admin123';  // Change for production
```

### 5. Build APK
```bash
# Debug build (for testing)
flutter build apk --debug

# Release build (production)
flutter build apk --release
```

### 6. Install on Device
```bash
# Via USB
flutter install

# Or manually
adb install build/app/outputs/flutter-apk/app-release.apk
```

## Running the App

### Development
```bash
flutter run
```

### Specific Device
```bash
# List devices
flutter devices

# Run on specific device
flutter run -d <device-id>
```

## Configuration

### Backend URL
The app connects to the backend API. Configure in the **Config** tab:

1. Open app
2. Go to **Config** tab (Settings icon)
3. Enter backend URL: `http://your-ip:8000`
4. Enter API Key: `admin123`
5. Tap  to save

### Default Settings
```dart
API Base URL: http://127.0.0.1:8000
API Key: admin123
Recognition Threshold: 0.45
Video Sample FPS: 1.0
Video Max Frames: 120
```

## App Screens

### 1. Home Screen
- Quick access to all features
- Display system status
- Recent attendance records

### 2. Config Tab
- Set backend URL
- Configure API key
- Adjust recognition parameters
- Health check status

### 3. Registration Tab
- Capture student photos
- Enter student details (name, email, roll number)
- Register face with backend
- View registration history

### 4. Monitor Tab
- Real-time camera feed
- Live face recognition
- Attendance marking
- View today's records

### 5. Admin Tab
- View all students
- Check attendance statistics
- Generate reports
- System administration

## API Integration

### Health Check
```dart
await apiService.healthCheck()
// Response: true/false
```

### Register Student
```dart
await apiService.registerStudent(
  name: 'John Doe',
  email: 'john@example.com',
  rollNumber: 'A123',
  photos: [file1, file2, file3],
)
```

### Recognize Face
```dart
final result = await apiService.recognizeFace(imageFile);
// Returns: RecognitionResult with user_id, similarity
```

### Mark Attendance
```dart
await apiService.autoAttend(
  userId: 'user123',
  similarity: 0.95,
)
```

## Architecture

### Project Structure
```
lib/
  main.dart              # App entry point
  services/
    api_service.dart    # Backend API client
    app_settings.dart   # Configuration & persistence
  screens/
    home_screen.dart
    config_screen.dart
    register_screen.dart
    monitor_screen.dart
    admin_screen.dart
  models/
    attendance_log.dart
    recognition_result.dart
    user.dart
  widgets/
    custom_button.dart
    status_card.dart
```

### State Management
- **Provider**: For app settings and state
- **ChangeNotifier**: For reactive updates
- **SharedPreferences**: For local persistence

### Camera Access
- Uses `camera` plugin for live feed
- `image_picker` for gallery selection
- `flutter_image_compress` for optimization

## Troubleshooting

### "Connection Refused" Error
- Check backend is running: `python api/main.py`
- Verify IP address is correct
- Check network connectivity (WiFi/Tailscale)

### "403 Forbidden" Error
- Wrong API key in Config
- Try: `admin123` for admin operations
- Verify API key matches backend settings

### "Permission Denied" Error
- Grant camera permission when prompted
- Allow storage access for image saving
- Check Android permissions in manifest

### "Face Not Recognized" Error
- Improve lighting in registration photos
- Register with more photos (3-5)
- Lower threshold in Config tab
- Try again with clearer image

### "No Devices Found" Error (Development)
```bash
# Enable USB debugging on phone
# Connect phone via USB
# Run:
flutter devices
adb devices
```

### App Crashes on Video Processing
- Use shorter videos
- Reduce `maxFrames` in Config
- Lower `sampleFps` value
- Restart app and try again

## Performance Tips

1. **Image Recognition**: ~200-500ms per image
2. **Video Processing**: Depends on frame rate and resolution
3. **Memory Usage**: ~500MB during video processing
4. **Battery**: Heavy camera usage drains battery quickly

## Security Considerations

 **Development Settings** (Current)
- API key: `admin123` (hardcoded in UI)
- No encryption on local database
- Basic error handling

 **For Production**
- Use secure authentication (OAuth 2.0, JWT)
- Encrypt sensitive data locally
- Implement biometric auth
- Add rate limiting
- Log all operations
- Use HTTPS for API

## Development

### Hot Reload
```bash
flutter run
# In console, press 'r' for hot reload
# Press 'R' for hot restart
```

### Enable Web Debugging
```bash
flutter run -d chrome --web-port 8888
```

### View Logs
```bash
flutter logs
```

### Profile Performance
```bash
flutter run --profile
```

## Testing

### Unit Tests
```bash
flutter test
```

### Widget Tests
```bash
flutter test --verbose
```

### Integration Tests
```bash
flutter test integration_test/
```

## Building for Production

### Generate Signing Key (Android)
```bash
keytool -genkey -v -keystore upload-keystore.jks \
  -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

### Build Release APK
```bash
flutter build apk --release
# Output: build/app/outputs/flutter-apk/app-release.apk
```

### Build App Bundle
```bash
flutter build appbundle --release
# Output: build/app/outputs/bundle/release/app-release.aab
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push to branch: `git push origin feature/amazing-feature`
5. Open Pull Request

## Dependencies

Core packages:
- `flutter`: UI framework
- `camera`: Live camera feed
- `image_picker`: Select images/videos
- `provider`: State management
- `http`: API client
- `shared_preferences`: Local storage
- `intl`: Date/time formatting

See `pubspec.yaml` for full list.

## License

This project is licensed under the MIT License - see LICENSE file for details.

## Support

For issues and questions:
- Create an issue on GitHub
- Check existing issues for solutions
- Review detailed logs with `flutter logs`

---

**Last Updated**: March 2026
**Version**: 1.0.0
**Flutter**: 3.0+
**Dart**: 3.0+
