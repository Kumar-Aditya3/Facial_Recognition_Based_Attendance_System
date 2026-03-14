class Candidate {
  Candidate({required this.userId, required this.name, required this.score});

  final String userId;
  final String name;
  final double score;

  factory Candidate.fromJson(Map<String, dynamic> json) {
    return Candidate(
      userId: (json['user_id'] as String?) ?? 'unknown',
      name: (json['name'] as String?) ?? 'unknown',
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class RecognitionResult {
  RecognitionResult({
    required this.status,
    required this.similarity,
    this.userId,
    this.isValid,
    this.message,
    this.topCandidates = const [],
  });

  final String status; // "success" or "unknown"
  final double similarity;
  final String? userId;
  final bool? isValid;
  final String? message;
  final List<Candidate> topCandidates;

  bool get isMatch => status == 'success' && userId != null;

  factory RecognitionResult.fromJson(Map<String, dynamic> json) {
    final candidatesJson = json['top_candidates'];
    final candidates = candidatesJson is List
        ? candidatesJson
            .whereType<Map>()
            .map((e) => Candidate.fromJson(Map<String, dynamic>.from(e)))
            .toList()
        : <Candidate>[];

    return RecognitionResult(
      status: (json['status'] as String?) ?? 'unknown',
      similarity: (json['similarity'] as num?)?.toDouble() ?? 0.0,
      userId: json['user'] as String?,
      isValid: json['is_valid'] as bool?,
      message: json['message'] as String?,
      topCandidates: candidates,
    );
  }
}
