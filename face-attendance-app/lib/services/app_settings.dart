import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

class AppSettings extends ChangeNotifier {
  static const _kBaseUrlKey = 'api_base_url';
  static const _kThresholdKey = 'recognize_threshold';
  static const _kIntervalKey = 'capture_interval_seconds';
  static const _kApiKeyKey = 'api_key';
  static const _kVideoSampleFpsKey = 'video_sample_fps';
  static const _kVideoMaxFramesKey = 'video_max_frames';

  bool _loaded = false;

  String _baseUrl = 'http://127.0.0.1:8000';
  double _threshold = 0.45;
  int _intervalSeconds = 2;
  String _apiKey = 'admin123';
  double _videoSampleFps = 1.0;
  int _videoMaxFrames = 120;

  bool get loaded => _loaded;
  String get baseUrl => _baseUrl;
  double get threshold => _threshold;
  int get intervalSeconds => _intervalSeconds;
  String get apiKey => _apiKey;
  double get videoSampleFps => _videoSampleFps;
  int get videoMaxFrames => _videoMaxFrames;
  bool get hasApiKey => _apiKey.trim().isNotEmpty;

  Future<void> load() async {
    final prefs = await SharedPreferences.getInstance();
    _baseUrl = prefs.getString(_kBaseUrlKey) ?? _baseUrl;
    _threshold = prefs.getDouble(_kThresholdKey) ?? _threshold;
    _intervalSeconds = prefs.getInt(_kIntervalKey) ?? _intervalSeconds;
    _apiKey = prefs.getString(_kApiKeyKey) ?? _apiKey;
    _videoSampleFps = prefs.getDouble(_kVideoSampleFpsKey) ?? _videoSampleFps;
    _videoMaxFrames = prefs.getInt(_kVideoMaxFramesKey) ?? _videoMaxFrames;

    _loaded = true;
    notifyListeners();
  }

  Future<void> update({
    String? baseUrl,
    double? threshold,
    int? intervalSeconds,
    String? apiKey,
    double? videoSampleFps,
    int? videoMaxFrames,
  }) async {
    final nextBaseUrl = baseUrl?.trim();
    if (nextBaseUrl != null && nextBaseUrl.isNotEmpty) {
      _baseUrl = nextBaseUrl.endsWith('/')
          ? nextBaseUrl.substring(0, nextBaseUrl.length - 1)
          : nextBaseUrl;
    }

    if (threshold != null) {
      _threshold = threshold.clamp(0.0, 1.0);
    }

    if (intervalSeconds != null) {
      _intervalSeconds = intervalSeconds.clamp(1, 30);
    }

    if (apiKey != null) {
      _apiKey = apiKey.trim();
    }
    if (videoSampleFps != null) {
      _videoSampleFps = videoSampleFps.clamp(0.1, 30.0);
    }
    if (videoMaxFrames != null) {
      _videoMaxFrames = videoMaxFrames.clamp(1, 2000);
    }

    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kBaseUrlKey, _baseUrl);
    await prefs.setDouble(_kThresholdKey, _threshold);
    await prefs.setInt(_kIntervalKey, _intervalSeconds);
    await prefs.setString(_kApiKeyKey, _apiKey);
    await prefs.setDouble(_kVideoSampleFpsKey, _videoSampleFps);
    await prefs.setInt(_kVideoMaxFramesKey, _videoMaxFrames);

    notifyListeners();
  }
}
