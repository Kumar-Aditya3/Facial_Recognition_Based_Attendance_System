import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../services/api_service.dart';
import '../services/app_settings.dart';
import 'settings_screen.dart';
import 'student_registration_screen.dart';
import 'teacher_monitor_screen.dart';
import 'my_attendance_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.cameras});

  final List<CameraDescription> cameras;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  bool _checking = false;
  bool? _apiOk;

  Future<void> _checkApi() async {
    setState(() {
      _checking = true;
      _apiOk = null;
    });

    final settings = context.read<AppSettings>();
    final api = ApiService(settings);

    try {
      final ok = await api.healthCheck();
      setState(() => _apiOk = ok);
    } catch (_) {
      setState(() => _apiOk = false);
    } finally {
      setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<AppSettings>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Attendance System'),
        actions: [
          IconButton(
            icon: const Icon(Icons.settings),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const SettingsScreen()),
              );
            },
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Backend API',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 8),
                    Text('URL: ${settings.baseUrl}'),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        FilledButton.icon(
                          onPressed: _checking ? null : _checkApi,
                          icon: const Icon(Icons.health_and_safety),
                          label: Text(_checking ? 'Checking...' : 'Health Check'),
                        ),
                        const SizedBox(width: 12),
                        if (_apiOk != null)
                          Text(
                            _apiOk == true ? '✓ OK' : '✗ Offline',
                            style: TextStyle(
                              fontWeight: FontWeight.bold,
                              color: _apiOk == true
                                  ? Colors.green
                                  : Theme.of(context).colorScheme.error,
                            ),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: () {
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => const StudentRegistrationScreen(),
                  ),
                );
              },
              icon: const Icon(Icons.person_add),
              label: const Text('Student: Register (3–5 photos)'),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: () {
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => const MyAttendanceScreen(),
                  ),
                );
              },
              icon: const Icon(Icons.receipt_long),
              label: const Text('Student: My Attendance'),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: () {
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => TeacherMonitorScreen(cameras: widget.cameras),
                  ),
                );
              },
              icon: const Icon(Icons.videocam),
              label: const Text('Teacher: Monitor Attendance (video + photo)'),
            ),
            const SizedBox(height: 16),
            Text(
              'Notes:\n• Student view requires a mapped student API key (STUDENT_API_KEY_MAP)\n• Monitoring captures frames and calls /recognize/ and /auto-attend/',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}
