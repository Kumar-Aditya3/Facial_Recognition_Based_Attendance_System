class VideoSummary {
  VideoSummary({
    required this.durationSec,
    required this.totalFrames,
    required this.fps,
    required this.sampledFrames,
    required this.processedFrames,
    required this.facesDetected,
    required this.matchesFound,
  });

  final double durationSec;
  final int totalFrames;
  final double fps;
  final int sampledFrames;
  final int processedFrames;
  final int facesDetected;
  final int matchesFound;

  factory VideoSummary.fromJson(Map<String, dynamic> json) {
    return VideoSummary(
      durationSec: (json['duration_sec'] as num?)?.toDouble() ?? 0.0,
      totalFrames: (json['total_frames'] as num?)?.toInt() ?? 0,
      fps: (json['fps'] as num?)?.toDouble() ?? 0.0,
      sampledFrames: (json['sampled_frames'] as num?)?.toInt() ?? 0,
      processedFrames: (json['processed_frames'] as num?)?.toInt() ?? 0,
      facesDetected: (json['faces_detected'] as num?)?.toInt() ?? 0,
      matchesFound: (json['matches_found'] as num?)?.toInt() ?? 0,
    );
  }
}

class VideoMatch {
  VideoMatch({
    required this.timestampSec,
    required this.userId,
    required this.similarity,
    required this.isMatch,
  });

  final double timestampSec;
  final String? userId;
  final double similarity;
  final bool isMatch;

  factory VideoMatch.fromJson(Map<String, dynamic> json) {
    return VideoMatch(
      timestampSec: (json['timestamp_sec'] as num?)?.toDouble() ?? 0.0,
      userId: json['user_id'] as String?,
      similarity: (json['similarity'] as num?)?.toDouble() ?? 0.0,
      isMatch: (json['is_match'] as bool?) ?? false,
    );
  }
}

class VideoAttendanceLog {
  VideoAttendanceLog({
    required this.timestampSec,
    required this.userId,
    required this.logged,
    required this.message,
    required this.similarity,
  });

  final double timestampSec;
  final String userId;
  final bool logged;
  final String message;
  final double similarity;

  factory VideoAttendanceLog.fromJson(Map<String, dynamic> json) {
    return VideoAttendanceLog(
      timestampSec: (json['timestamp_sec'] as num?)?.toDouble() ?? 0.0,
      userId: (json['user_id'] as String?) ?? 'unknown',
      logged: (json['logged'] as bool?) ?? false,
      message: (json['message'] as String?) ?? '',
      similarity: (json['similarity'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class VideoRecognitionResult {
  VideoRecognitionResult({
    required this.status,
    required this.videoSummary,
    required this.matches,
    required this.attendanceLogged,
  });

  final String status;
  final VideoSummary videoSummary;
  final List<VideoMatch> matches;
  final List<VideoAttendanceLog> attendanceLogged;

  factory VideoRecognitionResult.fromJson(Map<String, dynamic> json) {
    final rawMatches = json['matches'];
    final rawLogs = json['attendance_logged'];

    return VideoRecognitionResult(
      status: (json['status'] as String?) ?? 'unknown',
      videoSummary: VideoSummary.fromJson(
        Map<String, dynamic>.from((json['video_summary'] as Map?) ?? const {}),
      ),
      matches: rawMatches is List
          ? rawMatches
              .whereType<Map>()
              .map((e) => VideoMatch.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : <VideoMatch>[],
      attendanceLogged: rawLogs is List
          ? rawLogs
              .whereType<Map>()
              .map((e) => VideoAttendanceLog.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : <VideoAttendanceLog>[],
    );
  }
}
