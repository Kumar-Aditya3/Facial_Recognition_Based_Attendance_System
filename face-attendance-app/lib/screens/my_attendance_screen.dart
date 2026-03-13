import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../models/attendance_log.dart';
import '../services/api_service.dart';
import '../services/app_settings.dart';

class MyAttendanceScreen extends StatefulWidget {
  const MyAttendanceScreen({super.key});

  @override
  State<MyAttendanceScreen> createState() => _MyAttendanceScreenState();
}

class _MyAttendanceScreenState extends State<MyAttendanceScreen> {
  bool _loadingToday = false;
  bool _loadingRange = false;
  bool _loadingStats = false;

  List<AttendanceLog> _today = [];
  List<AttendanceLog> _range = [];
  Map<String, dynamic> _stats = {};

  DateTime _start = DateTime.now().subtract(const Duration(days: 30));
  DateTime _end = DateTime.now();

  Future<void> _loadToday() async {
    setState(() => _loadingToday = true);

    final api = ApiService(context.read<AppSettings>());
    try {
      final logs = await api.getMyAttendanceToday();
      setState(() => _today = logs);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      setState(() => _loadingToday = false);
    }
  }

  Future<void> _loadRange() async {
    setState(() => _loadingRange = true);

    final api = ApiService(context.read<AppSettings>());
    try {
      final logs = await api.getMyAttendanceRange(
        start: _start,
        end: _end,
      );
      setState(() => _range = logs);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      setState(() => _loadingRange = false);
    }
  }

  Future<void> _pickStart() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _start,
      firstDate: DateTime(2020, 1, 1),
      lastDate: DateTime.now().add(const Duration(days: 365)),
    );
    if (picked == null) return;
    setState(() {
      _start = picked;
      if (_start.isAfter(_end)) {
        _end = _start;
      }
    });
  }

  Future<void> _pickEnd() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _end,
      firstDate: DateTime(2020, 1, 1),
      lastDate: DateTime.now().add(const Duration(days: 365)),
    );
    if (picked == null) return;
    setState(() {
      _end = picked;
      if (_end.isBefore(_start)) {
        _start = _end;
      }
    });
  }

  Future<void> _loadStats() async {
    setState(() => _loadingStats = true);

    final api = ApiService(context.read<AppSettings>());
    try {
      final stats = await api.getMyAttendanceStats();
      setState(() => _stats = stats);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      setState(() => _loadingStats = false);
    }
  }

  @override
  void initState() {
    super.initState();
    // Auto-load today + stats on open.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _loadToday();
      _loadStats();
    });
  }

  @override
  Widget build(BuildContext context) {
    final fmt = DateFormat('yyyy-MM-dd');

    return Scaffold(
      appBar: AppBar(
        title: const Text('My Attendance'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _loadingToday ? null : _loadToday,
          ),
        ],
      ),
      body: DefaultTabController(
        length: 3,
        child: Column(
          children: [
            const TabBar(
              tabs: [
                Tab(text: 'Today'),
                Tab(text: 'Range'),
                Tab(text: 'Stats'),
              ],
            ),
            Expanded(
              child: TabBarView(
                children: [
                  _AttendanceList(
                    logs: _today,
                    loading: _loadingToday,
                    emptyText:
                        'No attendance logged today (or your key is not mapped).',
                  ),
                  Column(
                    children: [
                      Padding(
                        padding: const EdgeInsets.all(12),
                        child: Row(
                          children: [
                            Expanded(
                              child: OutlinedButton(
                                onPressed: _pickStart,
                                child: Text('Start: ${fmt.format(_start)}'),
                              ),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: OutlinedButton(
                                onPressed: _pickEnd,
                                child: Text('End: ${fmt.format(_end)}'),
                              ),
                            ),
                            const SizedBox(width: 8),
                            FilledButton(
                              onPressed: _loadingRange ? null : _loadRange,
                              child: const Text('Load'),
                            ),
                          ],
                        ),
                      ),
                      Expanded(
                        child: _AttendanceList(
                          logs: _range,
                          loading: _loadingRange,
                          emptyText: 'No records in this range.',
                        ),
                      ),
                    ],
                  ),
                  _StatsView(
                    stats: _stats,
                    loading: _loadingStats,
                    onRefresh: _loadStats,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AttendanceList extends StatelessWidget {
  const _AttendanceList({
    required this.logs,
    required this.loading,
    required this.emptyText,
  });

  final List<AttendanceLog> logs;
  final bool loading;
  final String emptyText;

  @override
  Widget build(BuildContext context) {
    if (loading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (logs.isEmpty) {
      return Center(child: Text(emptyText));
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

class _StatsView extends StatelessWidget {
  const _StatsView({
    required this.stats,
    required this.loading,
    required this.onRefresh,
  });

  final Map<String, dynamic> stats;
  final bool loading;
  final VoidCallback onRefresh;

  @override
  Widget build(BuildContext context) {
    if (loading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (stats.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Text('No stats available.'),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: onRefresh,
              icon: const Icon(Icons.refresh),
              label: const Text('Refresh'),
            ),
          ],
        ),
      );
    }

    final total = stats['total_entries'] ?? 0;
    final today = stats['today_entries'] ?? 0;
    final avg = stats['avg_confidence'] ?? 0;
    final fraud = stats['fraud_alerts'] ?? 0;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: ListTile(
            title: const Text('Total attendance entries'),
            trailing: Text('$total', style: const TextStyle(fontWeight: FontWeight.bold)),
          ),
        ),
        Card(
          child: ListTile(
            title: const Text('Today'),
            trailing: Text('$today', style: const TextStyle(fontWeight: FontWeight.bold)),
          ),
        ),
        Card(
          child: ListTile(
            title: const Text('Average confidence'),
            trailing: Text('$avg', style: const TextStyle(fontWeight: FontWeight.bold)),
          ),
        ),
        Card(
          child: ListTile(
            title: const Text('Fraud alerts'),
            trailing: Text('$fraud', style: const TextStyle(fontWeight: FontWeight.bold)),
          ),
        ),
        const SizedBox(height: 12),
        FilledButton.icon(
          onPressed: onRefresh,
          icon: const Icon(Icons.refresh),
          label: const Text('Refresh'),
        ),
      ],
    );
  }
}
