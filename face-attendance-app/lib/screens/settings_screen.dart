import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../services/app_settings.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final _formKey = GlobalKey<FormState>();

  late final TextEditingController _baseUrl;
  late final TextEditingController _threshold;
  late final TextEditingController _interval;
  late final TextEditingController _apiKey;
  late final TextEditingController _videoSampleFps;
  late final TextEditingController _videoMaxFrames;

  @override
  void initState() {
    super.initState();
    final settings = context.read<AppSettings>();
    _baseUrl = TextEditingController(text: settings.baseUrl);
    _threshold = TextEditingController(text: settings.threshold.toString());
    _interval = TextEditingController(text: settings.intervalSeconds.toString());
    _apiKey = TextEditingController(text: settings.apiKey);
    _videoSampleFps = TextEditingController(text: settings.videoSampleFps.toString());
    _videoMaxFrames = TextEditingController(text: settings.videoMaxFrames.toString());
  }

  @override
  void dispose() {
    _baseUrl.dispose();
    _threshold.dispose();
    _interval.dispose();
    _apiKey.dispose();
    _videoSampleFps.dispose();
    _videoMaxFrames.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;

    final threshold = double.tryParse(_threshold.text.trim());
    final interval = int.tryParse(_interval.text.trim());
    final videoSampleFps = double.tryParse(_videoSampleFps.text.trim());
    final videoMaxFrames = int.tryParse(_videoMaxFrames.text.trim());

    await context.read<AppSettings>().update(
          baseUrl: _baseUrl.text.trim(),
          threshold: threshold,
          intervalSeconds: interval,
          apiKey: _apiKey.text,
          videoSampleFps: videoSampleFps,
          videoMaxFrames: videoMaxFrames,
        );

    if (!mounted) return;
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: ListView(
            children: [
              TextFormField(
                controller: _baseUrl,
                decoration: const InputDecoration(
                  labelText: 'API Base URL',
                  hintText: 'http://192.168.x.x:8000',
                  border: OutlineInputBorder(),
                ),
                validator: (v) {
                  final value = (v ?? '').trim();
                  if (value.isEmpty) return 'Required';
                  final uri = Uri.tryParse(value);
                  if (uri == null || !uri.hasScheme || uri.host.isEmpty) {
                    return 'Enter a valid URL (with http/https)';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _apiKey,
                decoration: const InputDecoration(
                  labelText: 'API Key (optional)',
                  hintText: 'X-API-Key value',
                  border: OutlineInputBorder(),
                ),
                obscureText: true,
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _threshold,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Recognition threshold',
                  hintText: '0.45',
                  border: OutlineInputBorder(),
                ),
                validator: (v) {
                  final value = double.tryParse((v ?? '').trim());
                  if (value == null) return 'Enter a number';
                  if (value < 0 || value > 1) return 'Must be between 0 and 1';
                  return null;
                },
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _interval,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Capture interval (seconds)',
                  hintText: '2',
                  border: OutlineInputBorder(),
                ),
                validator: (v) {
                  final value = int.tryParse((v ?? '').trim());
                  if (value == null) return 'Enter a number';
                  if (value < 1 || value > 30) return 'Must be between 1 and 30';
                  return null;
                },
              ),
              const SizedBox(height: 24),
              TextFormField(
                controller: _videoSampleFps,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: const InputDecoration(
                  labelText: 'Video sample FPS',
                  hintText: '1.0',
                  border: OutlineInputBorder(),
                ),
                validator: (v) {
                  final value = double.tryParse((v ?? '').trim());
                  if (value == null) return 'Enter a number';
                  if (value <= 0 || value > 30) return 'Must be > 0 and <= 30';
                  return null;
                },
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _videoMaxFrames,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Video max frames',
                  hintText: '120',
                  border: OutlineInputBorder(),
                ),
                validator: (v) {
                  final value = int.tryParse((v ?? '').trim());
                  if (value == null) return 'Enter a number';
                  if (value < 1 || value > 2000) return 'Must be between 1 and 2000';
                  return null;
                },
              ),
              const SizedBox(height: 24),
              FilledButton(
                onPressed: _save,
                child: const Text('Save'),
              ),
              const SizedBox(height: 12),
              Text(
                'Tip: On Android emulator, use http://10.0.2.2:8000 to reach your PC.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
