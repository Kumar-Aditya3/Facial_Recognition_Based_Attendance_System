import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../models/attendance_log.dart';
import '../models/recognition_result.dart';
import '../models/video_recognition_result.dart';
import 'app_settings.dart';

class ApiException implements Exception {
  ApiException(this.message);
  final String message;

  @override
  String toString() => message;
}

class ApiService {
  ApiService(this.settings);

  final AppSettings settings;

  Uri _uri(String path, {Map<String, String>? query}) {
    final base = settings.baseUrl;
    final normalizedPath = path.startsWith('/') ? path : '/$path';

    final raw = Uri.parse('$base$normalizedPath');
    if (query == null || query.isEmpty) return raw;

    // Merge with any existing query params.
    final merged = <String, String>{};
    merged.addAll(raw.queryParameters);
    merged.addAll(query);

    return raw.replace(queryParameters: merged);
  }

  Map<String, String> _headers({bool json = false}) {
    final h = <String, String>{};
    if (json) {
      h['Content-Type'] = 'application/json';
    }
    if (settings.apiKey.trim().isNotEmpty) {
      h['X-API-Key'] = settings.apiKey.trim();
    }
    return h;
  }

  String _formatErrorDetail(dynamic detail, int statusCode, String fallback) {
    if (detail == null) {
      return '$fallback (HTTP $statusCode)';
    }
    if (detail is String) {
      return detail;
    }
    try {
      return jsonEncode(detail);
    } catch (_) {
      return detail.toString();
    }
  }

  Future<bool> healthCheck() async {
    final res = await http.post(
      _uri('/health/'),
      headers: _headers(json: true),
    );
    return res.statusCode == 200;
  }

  Future<Map<String, dynamic>> registerStudent({
    required String name,
    String? email,
    String? rollNumber,
    required List<File> photos,
  }) async {
    if (photos.isEmpty) {
      throw ApiException('Please add at least 1 photo.');
    }

    // Backend currently expects name as query param: /register/?name=...
    final request = http.MultipartRequest(
      'POST',
      _uri('/register/', query: {'name': name}),
    );

    if (email != null && email.trim().isNotEmpty) {
      request.fields['email'] = email.trim();
    }
    if (rollNumber != null && rollNumber.trim().isNotEmpty) {
      request.fields['roll_number'] = rollNumber.trim();
    }

    for (final photo in photos) {
      request.files.add(await http.MultipartFile.fromPath('files', photo.path));
    }

    request.headers.addAll(_headers());

    final streamed = await request.send();
    final body = await streamed.stream.bytesToString();

    dynamic decoded;
    try {
      decoded = jsonDecode(body);
    } catch (_) {
      decoded = {'detail': body};
    }

    if (streamed.statusCode >= 200 && streamed.statusCode < 300) {
      return Map<String, dynamic>.from(decoded as Map);
    }

    final detail = decoded is Map ? decoded['detail'] : null;
    throw ApiException(
      _formatErrorDetail(detail, streamed.statusCode, 'Registration failed'),
    );
  }

  Future<RecognitionResult> recognizeFace(File photo, {double? threshold}) async {
    final request = http.MultipartRequest(
      'POST',
      _uri(
        '/recognize/',
        query: threshold == null ? null : {'threshold': threshold.toString()},
      ),
    );
    request.files.add(await http.MultipartFile.fromPath('file', photo.path));

    request.headers.addAll(_headers());

    final streamed = await request.send();
    final body = await streamed.stream.bytesToString();

    if (streamed.statusCode < 200 || streamed.statusCode >= 300) {
      throw ApiException('Recognition failed (HTTP ${streamed.statusCode})');
    }

    final decoded = jsonDecode(body);
    return RecognitionResult.fromJson(Map<String, dynamic>.from(decoded as Map));
  }

  Future<VideoRecognitionResult> recognizeVideo(
    File video, {
    double? threshold,
    double? sampleFps,
    int? maxFrames,
    bool autoAttend = false,
  }) async {
    final query = <String, String>{
      'auto_attend': autoAttend ? 'true' : 'false',
    };
    if (threshold != null) query['threshold'] = threshold.toString();
    if (sampleFps != null) query['sample_fps'] = sampleFps.toString();
    if (maxFrames != null) query['max_frames'] = maxFrames.toString();

    final request = http.MultipartRequest(
      'POST',
      _uri('/recognize-video/', query: query),
    );
    request.files.add(await http.MultipartFile.fromPath('file', video.path));
    request.headers.addAll(_headers());

    final streamed = await request.send();
    final body = await streamed.stream.bytesToString();
    dynamic decoded;
    try {
      decoded = jsonDecode(body);
    } catch (_) {
      decoded = {'detail': body};
    }

    if (streamed.statusCode < 200 || streamed.statusCode >= 300) {
      final detail = decoded is Map ? decoded['detail'] : null;
      throw ApiException(
        _formatErrorDetail(detail, streamed.statusCode, 'Video recognition failed'),
      );
    }

    return VideoRecognitionResult.fromJson(Map<String, dynamic>.from(decoded as Map));
  }

  Future<Map<String, dynamic>> autoAttend({
    required String userId,
    required double similarity,
  }) async {
    final res = await http.post(
      _uri('/auto-attend/'),
      headers: _headers(json: true),
      body: jsonEncode({'user_id': userId, 'similarity': similarity}),
    );

    final decoded = jsonDecode(res.body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return Map<String, dynamic>.from(decoded as Map);
    }

    final detail = decoded is Map ? decoded['detail'] : null;
    throw ApiException(
      _formatErrorDetail(detail, res.statusCode, 'Auto-attend failed'),
    );
  }

  Future<List<AttendanceLog>> getTodayAttendance() async {
    final res = await http.get(_uri('/attendance/today'), headers: _headers());
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw ApiException('Failed to fetch today\'s attendance (HTTP ${res.statusCode})');
    }

    final decoded = jsonDecode(res.body);
    final logs = (decoded is Map ? decoded['logs'] : null);
    if (logs is! List) return [];

    return logs
        .whereType<Map>()
        .map((e) => AttendanceLog.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<List<AttendanceLog>> getMyAttendanceToday() async {
    final res = await http.get(_uri('/attendance/me/today'), headers: _headers());
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw ApiException('Failed to fetch my attendance (HTTP ${res.statusCode})');
    }

    final decoded = jsonDecode(res.body);
    final logs = (decoded is Map ? decoded['logs'] : null);
    if (logs is! List) return [];

    return logs
        .whereType<Map>()
        .map((e) => AttendanceLog.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<Map<String, dynamic>> getMyAttendanceStats() async {
    final res = await http.get(_uri('/attendance/me/stats'), headers: _headers());
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw ApiException('Failed to fetch stats (HTTP ${res.statusCode})');
    }

    final decoded = jsonDecode(res.body);
    if (decoded is! Map) return {};
    final stats = decoded['stats'];
    if (stats is! Map) return {};
    return Map<String, dynamic>.from(stats);
  }

  Future<List<AttendanceLog>> getMyAttendanceRange({
    required DateTime start,
    required DateTime end,
  }) async {
    final qs = {
      'start_date': start.toIso8601String().substring(0, 10),
      'end_date': end.toIso8601String().substring(0, 10),
    };

    final res = await http.get(
      _uri('/attendance/me/range', query: qs),
      headers: _headers(),
    );
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw ApiException('Failed to fetch range (HTTP ${res.statusCode})');
    }

    final decoded = jsonDecode(res.body);
    final logs = (decoded is Map ? decoded['logs'] : null);
    if (logs is! List) return [];

    return logs
        .whereType<Map>()
        .map((e) => AttendanceLog.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }
}
