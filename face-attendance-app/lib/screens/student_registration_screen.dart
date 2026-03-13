import 'dart:io';

import 'package:flutter_image_compress/flutter_image_compress.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';

import '../services/api_service.dart';
import '../services/app_settings.dart';

class StudentRegistrationScreen extends StatefulWidget {
  const StudentRegistrationScreen({super.key});

  @override
  State<StudentRegistrationScreen> createState() => _StudentRegistrationScreenState();
}

class _StudentRegistrationScreenState extends State<StudentRegistrationScreen> {
  final _formKey = GlobalKey<FormState>();

  final _name = TextEditingController();
  final _email = TextEditingController();
  final _roll = TextEditingController();

  final _picker = ImagePicker();
  final List<File> _photos = [];

  bool _submitting = false;
  String? _status;

  static const int _minPhotos = 3;
  static const int _maxPhotos = 5;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _roll.dispose();
    super.dispose();
  }

  Future<void> _addPhoto(ImageSource source) async {
    if (_photos.length >= _maxPhotos) return;

    final x = await _picker.pickImage(
      source: source,
      preferredCameraDevice:
          source == ImageSource.camera ? CameraDevice.front : CameraDevice.rear,
      imageQuality: 85,
    );

    if (x == null) return;

    final normalized = await _normalizeCapturedPhoto(File(x.path));

    setState(() {
      _photos.add(normalized);
      _status = null;
    });
  }

  Future<File> _normalizeCapturedPhoto(File source) async {
    final tempDir = await getTemporaryDirectory();
    final targetPath =
        '${tempDir.path}/registration_${DateTime.now().microsecondsSinceEpoch}.jpg';

    final normalized = await FlutterImageCompress.compressAndGetFile(
      source.absolute.path,
      targetPath,
      quality: 95,
      format: CompressFormat.jpeg,
      autoCorrectionAngle: true,
      keepExif: false,
    );

    final result = File(normalized?.path ?? source.path);
    final bytes = await result.length();
    debugPrint(
      'registration photo normalized src=${source.path} dst=${result.path} bytes=$bytes',
    );
    return result;
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_photos.length < _minPhotos) {
      setState(() => _status = 'Please capture at least $_minPhotos photos.');
      return;
    }

    setState(() {
      _submitting = true;
      _status = 'Registering...';
    });

    final settings = context.read<AppSettings>();
    final api = ApiService(settings);

    try {
      final res = await api.registerStudent(
        name: _name.text.trim(),
        email: _email.text.trim(),
        rollNumber: _roll.text.trim(),
        photos: List.of(_photos),
      );

      final userId = res['user_id'];
      final msg = res['message'] ?? 'Registered!';

      setState(() {
        _status = '$msg\nUser ID: $userId';
      });

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Registration successful')), 
      );
    } catch (e) {
      setState(() => _status = 'Error: $e');
    } finally {
      setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final canSubmit = !_submitting;

    return Scaffold(
      appBar: AppBar(title: const Text('Student Registration')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: ListView(
            children: [
              Text(
                'Capture 3–5 clear photos (good lighting) for best recognition.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _name,
                decoration: const InputDecoration(
                  labelText: 'Name',
                  border: OutlineInputBorder(),
                ),
                validator: (v) => (v ?? '').trim().isEmpty ? 'Required' : null,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _email,
                decoration: const InputDecoration(
                  labelText: 'Email',
                  border: OutlineInputBorder(),
                ),
                keyboardType: TextInputType.emailAddress,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _roll,
                decoration: const InputDecoration(
                  labelText: 'Roll Number',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: _photos.length >= _maxPhotos
                          ? null
                          : () => _addPhoto(ImageSource.camera),
                      icon: const Icon(Icons.photo_camera),
                      label: Text('Capture (${_photos.length}/$_maxPhotos)'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: _photos.length >= _maxPhotos
                          ? null
                          : () => _addPhoto(ImageSource.gallery),
                      icon: const Icon(Icons.photo_library_outlined),
                      label: const Text('Import'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              if (_photos.isEmpty)
                const Text('No photos yet.'),
              if (_photos.isNotEmpty)
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (var i = 0; i < _photos.length; i++)
                      Stack(
                        children: [
                          ClipRRect(
                            borderRadius: BorderRadius.circular(8),
                            child: Image.file(
                              _photos[i],
                              width: 110,
                              height: 110,
                              fit: BoxFit.cover,
                            ),
                          ),
                          Positioned(
                            right: 0,
                            top: 0,
                            child: IconButton(
                              icon: const Icon(Icons.close),
                              color: Colors.red,
                              onPressed: () => setState(() => _photos.removeAt(i)),
                            ),
                          ),
                        ],
                      )
                  ],
                ),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: canSubmit ? _submit : null,
                child: _submitting
                    ? const SizedBox(
                        height: 18,
                        width: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Submit Registration'),
              ),
              const SizedBox(height: 12),
              if (_status != null)
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Text(_status!),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
