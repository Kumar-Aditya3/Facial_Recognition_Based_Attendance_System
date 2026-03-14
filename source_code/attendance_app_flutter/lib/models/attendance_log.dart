class AttendanceLog {
  AttendanceLog({
    required this.id,
    required this.userId,
    required this.timestamp,
    required this.confidence,
    required this.isValid,
  });

  final int id;
  final String userId;
  final String timestamp;
  final double confidence;
  final bool isValid;

  factory AttendanceLog.fromJson(Map<String, dynamic> json) {
    return AttendanceLog(
      id: (json['id'] as num?)?.toInt() ?? 0,
      userId: (json['user_id'] as String?) ?? 'unknown',
      timestamp: (json['timestamp'] as String?) ?? '',
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.0,
      isValid: (json['is_valid'] as bool?) ?? true,
    );
  }
}
