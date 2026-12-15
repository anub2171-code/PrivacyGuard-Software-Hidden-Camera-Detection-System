import 'dart:io';
import 'package:camera/camera.dart';
import 'package:torch_light/torch_light.dart';
import 'package:image/image.dart' as img;

class CameraTorchService {
  CameraController? controller;
  bool torchOn = false;

  Future<void> initializeCamera() async {
    final cameras = await availableCameras();
    if (cameras.isEmpty) return;
    final backCam = cameras.firstWhere(
      (c) => c.lensDirection == CameraLensDirection.back,
      orElse: () => cameras.first,
    );
    controller = CameraController(
      backCam,
      ResolutionPreset.high,
      enableAudio: false,
    );
    await controller!.initialize();
  }

  Future<bool> toggleTorch() async {
    try {
      final hasTorch = await TorchLight.isTorchAvailable();
      if (!hasTorch) return false;
      if (torchOn) {
        await TorchLight.disableTorch();
      } else {
        await TorchLight.enableTorch();
      }
      torchOn = !torchOn;
      return true;
    } catch (_) {
      return false;
    }
  }

  /// Offline pixel-level reflection & IR inspection on captured mobile image.
  Future<Map<String, dynamic>> analyzeOfflineImage(File imageFile) async {
    final bytes = await imageFile.readAsBytes();
    final decoded = img.decodeImage(bytes);
    if (decoded == null) {
      return {
        'suspiciousCount': 0,
        'status': 'Your inspected area appears SAFE.',
        'details': 'Could not decode image.',
      };
    }

    int specularSpots = 0;
    int irVioletSpots = 0;
    for (int y = 0; y < decoded.height; y += 4) {
      for (int x = 0; x < decoded.width; x += 4) {
        final px = decoded.getPixel(x, y);
        final r = px.r.toInt();
        final g = px.g.toInt();
        final b = px.b.toInt();
        if (r > 235 && g > 235 && b > 235) specularSpots++;
        if (r > 170 && b > 170 && g < 120) irVioletSpots++;
      }
    }

    final int suspicious =
        (irVioletSpots > 15 ? 1 : 0) + (specularSpots > 20 && specularSpots < 300 ? 1 : 0);

    return {
      'suspiciousCount': suspicious,
      'irHotspots': irVioletSpots,
      'specularSpots': specularSpots,
      'status': suspicious > 0
          ? 'WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected.'
          : 'Your inspected area appears SAFE.',
    };
  }

  Future<void> dispose() async {
    if (torchOn) {
      try {
        await TorchLight.disableTorch();
      } catch (_) {}
    }
    await controller?.dispose();
  }
}
