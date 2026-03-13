import 'dart:async';
import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/attendance_log.dart';
import '../models/recognition_result.dart';
import '../models/video_recognition_result.dart';
import '../services/api_service.dart';
import '../services/app_settings.dart';

class TeacherMonitorScreen extends StatefulWidget {
  const TeacherMonitorScreen({super.key, required this.cameras});

  final List<CameraDescription> cameras;

  @override
  State<TeacherMonitorScreen> createState() => _TeacherMonitorScreenState();
}

class _TeacherMonitorScreenState extends State<TeacherMonitorScreen> {
  CameraController? _controller;
  bool _initializing = true;
  bool _monitoring = false;
  bool _busy = false;
  bool _uploadingVideo = false;

  Timer? _timer;
  String _status = 'Idle';

  final List<_ScanEvent> _events = [];
  List<AttendanceLog> _today = [];
  VideoRecognitionResult? _lastVideoResult;

  CameraDescription? _pickCamera() {
    // Prefer front camera (phone facing students), fallback to first.
    final front = widget.cameras.where((c) => c.lensDirection == CameraLensDirection.front);
    if (front.isNotEmpty) return front.first;
    return widget.cameras.isNotEmpty ? widget.cameras.first : null;
  }

  @override
  void initState() {
    super.initState();
    _initCamera();
  }

  Future<void> _initCamera() async {
    final cam = _pickCamera();
    if (cam == null) {
      setState(() {
        _status = 'No camera found';
        _initializing = false;
      });
      return;
    }

    final controller = CameraController(
      cam,
      ResolutionPreset.medium,
      enableAudio: false,
      imageFormatGroup: ImageFormatGroup.jpeg,
    );

    try {
      await controller.initialize();
      if (!mounted) return;
      setState(() {
        _controller = controller;
        _initializing = false;
        _status = 'Ready';
      });
    } catch (e) {
      setState(() {
        _status = 'Camera init error: $e';
        _initializing = false;
      });
      await controller.dispose();
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _controller?.dispose();
    super.dispose();
  }

  Future<void> _refreshToday() async {
    final settings = context.read<AppSettings>();
    final api = ApiService(settings);
    try {
      final logs = await api.getTodayAttendance();
      setState(() => _today = logs);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed to load today: $e')),
      );
    }
  }

  Future<void> _start() async {
    if (_monitoring) return;
    if (_controller == null || !_controller!.value.isInitialized) return;

    // Read settings before any await to avoid using BuildContext across async gaps.
    final settings = context.read<AppSettings>();
    final interval = settings.intervalSeconds;

    setState(() {
      _monitoring = true;
      _status = 'Monitoring...';
    });

    await _refreshToday();

    _timer = Timer.periodic(Duration(seconds: interval), (_) => _tick());
  }

  void _stop() {
    _timer?.cancel();
    _timer = null;
    setState(() {
      _monitoring = false;
      _status = 'Stopped';
    });
  }

  Future<void> _tick() async {
    if (!_monitoring) return;
    await _scanOnce();
  }

  Future<void> _scanOnce() async {
    if (_busy) return;

    final controller = _controller;
    if (controller == null || !controller.value.isInitialized) return;

    _busy = true;
    final settings = context.read<AppSettings>();
    final api = ApiService(settings);

    try {
      final shot = await controller.takePicture();
      final file = File(shot.path);

      final RecognitionResult rec = await api.recognizeFace(
        file,
        threshold: settings.threshold,
      );

      if (!mounted) return;

      if (rec.isMatch) {
        final userId = rec.userId!;
        final attendRes = await api.autoAttend(
          userId: userId,
          similarity: rec.similarity,
        );

        final logged = attendRes['logged'] == true;

        setState(() {
          _events.insert(
            0,
            _ScanEvent(
              userId: userId,
              similarity: rec.similarity,
              timestamp: DateTime.now(),
              valid: logged,
            ),
          );

          _status = logged
              ? 'Logged: $userId (${(rec.similarity * 100).toStringAsFixed(1)}%)'
              : 'Duplicate: $userId (${(rec.similarity * 100).toStringAsFixed(1)}%)';
        });

        await _refreshToday();
      } else {
        setState(() {
          final msg = rec.message?.trim().isNotEmpty == true ? rec.message!.trim() : 'no match';
          _status = 'Scanning... ($msg, ${(rec.similarity * 100).toStringAsFixed(1)}%)';
        });
      }

      // Best-effort cleanup (tmp file)
      try {
        await file.delete();
      } catch (_) {}
    } catch (e) {
      if (!mounted) return;
      setState(() => _status = 'Error: $e');
    } finally {
      _busy = false;
    }
  }

  Future<void> _uploadVideo() async {
    if (_uploadingVideo || _monitoring || _busy) return;

    final picker = ImagePicker();
    final picked = await picker.pickVideo(source: ImageSource.gallery);
    if (picked == null) return;

    final settings = context.read<AppSettings>();
    final api = ApiService(settings);

    setState(() {
      _uploadingVideo = true;
      _status = 'Processing uploaded video...';
      _lastVideoResult = null;
    });

    try {
      final result = await api.recognizeVideo(
        File(picked.path),
        threshold: settings.threshold,
        sampleFps: settings.videoSampleFps,
        maxFrames: settings.videoMaxFrames,
        autoAttend: true,
      );

      if (!mounted) return;
      setState(() {
        _lastVideoResult = result;
        _status =
            'Video done: ${result.videoSummary.processedFrames} frames, ${result.videoSummary.matchesFound} matches';
      });
      await _refreshToday();
    } catch (e) {
      if (!mounted) return;
      setState(() => _status = 'Video upload failed: $e');
    } finally {
      if (mounted) {
        setState(() => _uploadingVideo = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Teacher Monitor'),
        actions: [
          IconButton(
            onPressed: _refreshToday,
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh today',
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            flex: 2,
            child: Container(
              color: Colors.black,
              child: _initializing
                  ? const Center(child: CircularProgressIndicator())
                  : controller == null
                      ? Center(
                          child: Text(
                            _status,
                            style: const TextStyle(color: Colors.white),
                          ),
                        )
                      : CameraPreview(controller),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  _status,
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _monitoring ? null : _start,
                        icon: const Icon(Icons.play_arrow),
                        label: const Text('Start (Video)'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: FilledButton.tonalIcon(
                        onPressed: _monitoring ? _stop : null,
                        icon: const Icon(Icons.stop),
                        label: const Text('Stop'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                FilledButton.tonalIcon(
                  onPressed: (_monitoring || _busy) ? null : _scanOnce,
                  icon: const Icon(Icons.camera),
                  label: const Text('Scan Now (Photo)'),
                ),
                const SizedBox(height: 10),
                FilledButton.tonalIcon(
                  onPressed: (_monitoring || _busy || _uploadingVideo) ? null : _uploadVideo,
                  icon: const Icon(Icons.video_file),
                  label: Text(_uploadingVideo ? 'Processing Video...' : 'Upload Video'),
                ),
                if (_lastVideoResult != null) ...[
                  const SizedBox(height: 10),
                  _VideoSummaryCard(result: _lastVideoResult!),
                ],
              ],
            ),
          ),
          Expanded(
            flex: 2,
            child: DefaultTabController(
              length: 2,
              child: Column(
                children: [
                  const TabBar(
                    tabs: [
                      Tab(text: 'Today'),
                      Tab(text: 'Events'),
                    ],
                  ),
                  Expanded(
                    child: TabBarView(
                      children: [
                        _TodayList(logs: _today),
                        _EventsList(events: _events),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _TodayList extends StatelessWidget {
  const _TodayList({required this.logs});

  final List<AttendanceLog> logs;

  @override
  Widget build(BuildContext context) {
    if (logs.isEmpty) {
      return const Center(child: Text('No logs yet today.'));
    }

    return ListView.separated(
      itemCount: logs.length,
      separatorBuilder: (_, __) => const Divider(height: 1),
      itemBuilder: (context, i) {
        final l = logs[i];
        return ListTile(
          title: Text(l.userId),
          subtitle: Text(l.timestamp),
          trailing: Text('${(l.confidence * 100).toStringAsFixed(0)}%'),
        );
      },
    );
  }
}

class _EventsList extends StatelessWidget {
  const _EventsList({required this.events});

  final List<_ScanEvent> events;

  @override
  Widget build(BuildContext context) {
    if (events.isEmpty) {
      return const Center(child: Text('No scan events yet.'));
    }

    final fmt = DateFormat('HH:mm:ss');

    return ListView.separated(
      itemCount: events.length,
      separatorBuilder: (_, __) => const Divider(height: 1),
      itemBuilder: (context, i) {
        final e = events[i];
        return ListTile(
          title: Text(e.userId),
          subtitle: Text(fmt.format(e.timestamp)),
          trailing: Text('${(e.similarity * 100).toStringAsFixed(0)}%'),
        );
      },
    );
  }
}

class _ScanEvent {
  _ScanEvent({
    required this.userId,
    required this.similarity,
    required this.timestamp,
    required this.valid,
  });

  final String userId;
  final double similarity;
  final DateTime timestamp;
  final bool valid;
}

class _VideoSummaryCard extends StatelessWidget {
  const _VideoSummaryCard({required this.result});

  final VideoRecognitionResult result;

  @override
  Widget build(BuildContext context) {
    final s = result.videoSummary;
    final logs = result.attendanceLogged;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Last Uploaded Video', style: TextStyle(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            Text(
              'Duration: ${s.durationSec.toStringAsFixed(1)}s | FPS: ${s.fps.toStringAsFixed(2)} | '
              'Processed: ${s.processedFrames} | Matches: ${s.matchesFound}',
            ),
            const SizedBox(height: 8),
            if (logs.isEmpty)
              const Text('No attendance logged from upload.')
            else
              Text('Attendance updates: ${logs.length} (${logs.where((e) => e.logged).length} valid)'),
          ],
        ),
      ),
    );
  }
}
