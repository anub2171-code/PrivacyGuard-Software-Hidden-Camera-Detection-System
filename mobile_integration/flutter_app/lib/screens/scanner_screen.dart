import 'dart:async';
import 'dart:io';
import 'package:camera/camera.dart';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../services/camera_torch_service.dart';
import '../services/network_scanner_service.dart';

class NativeScannerScreen extends StatefulWidget {
  const NativeScannerScreen({super.key});

  @override
  State<NativeScannerScreen> createState() => _NativeScannerScreenState();
}

class _NativeScannerScreenState extends State<NativeScannerScreen> {
  final CameraTorchService _cameraService = CameraTorchService();
  final NativeNetworkScannerService _netService = NativeNetworkScannerService();
  final ImagePicker _picker = ImagePicker();

  bool _isOnline = true;
  String _statusText = 'Ready to inspect surroundings.';
  StreamSubscription<List<ConnectivityResult>>? _connSub;

  @override
  void initState() {
    super.initState();
    _initAll();
  }

  Future<void> _initAll() async {
    await _cameraService.initializeCamera();
    _connSub = Connectivity().onConnectivityChanged.listen((results) {
      final online = !results.contains(ConnectivityResult.none);
      if (mounted) setState(() => _isOnline = online);
    });
    if (mounted) setState(() {});
  }

  Future<void> _captureAndInspectOffline() async {
    final ctrl = _cameraService.controller;
    if (ctrl == null || !ctrl.value.isInitialized) return;
    final xfile = await ctrl.takePicture();
    final result = await _cameraService.analyzeOfflineImage(File(xfile.path));
    setState(() {
      _statusText =
          '${result['status']} (IR hotspots: ${result['irHotspots']}, Reflections: ${result['specularSpots']})';
    });
  }

  Future<void> _pickGalleryPhotos() async {
    final files = await _picker.pickMultiImage();
    if (files.isEmpty) return;
    int totalSuspicious = 0;
    for (final f in files) {
      final res = await _cameraService.analyzeOfflineImage(File(f.path));
      totalSuspicious += (res['suspiciousCount'] as int? ?? 0);
    }
    setState(() {
      _statusText = totalSuspicious > 0
          ? 'WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected.'
          : 'Your inspected area appears SAFE.';
    });
  }

  Future<void> _runNetworkCheck() async {
    if (!_isOnline) {
      setState(() => _statusText = 'Offline Mode active. Connect to Wi-Fi for network scan.');
      return;
    }
    setState(() => _statusText = 'Scanning Wi-Fi subnet for RTSP/ONVIF cameras...');
    final res = await _netService.scanSubnetPorts();
    final hits = (res['suspiciousHosts'] as List).length;
    setState(() {
      _statusText = hits > 0
          ? 'WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected. ($hits network port hits)'
          : 'Your inspected area appears SAFE. (Wi-Fi: ${res['wifiName']})';
    });
  }

  @override
  void dispose() {
    _connSub?.cancel();
    _cameraService.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ctrl = _cameraService.controller;
    return Scaffold(
      appBar: AppBar(
        title: const Text('PrivacyGuard Mobile Scanner'),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: Chip(
              label: Text(_isOnline ? 'Online Mode' : 'Offline Mode'),
            ),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: ctrl != null && ctrl.value.isInitialized
                ? CameraPreview(ctrl)
                : const Center(child: Text('Initializing Camera...')),
          ),
          Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(_statusText, style: const TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    ElevatedButton.icon(
                      onPressed: _captureAndInspectOffline,
                      icon: const Icon(Icons.search),
                      label: const Text('Inspect Frame'),
                    ),
                    OutlinedButton.icon(
                      onPressed: () async {
                        await _cameraService.toggleTorch();
                        setState(() {});
                      },
                      icon: Icon(_cameraService.torchOn ? Icons.flash_on : Icons.flash_off),
                      label: Text(_cameraService.torchOn ? 'Flashlight ON' : 'Flashlight OFF'),
                    ),
                    OutlinedButton.icon(
                      onPressed: _pickGalleryPhotos,
                      icon: const Icon(Icons.photo_library),
                      label: const Text('Gallery Photos'),
                    ),
                    if (_isOnline)
                      OutlinedButton.icon(
                        onPressed: _runNetworkCheck,
                        icon: const Icon(Icons.wifi_find),
                        label: const Text('Wi-Fi Camera Scan'),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
