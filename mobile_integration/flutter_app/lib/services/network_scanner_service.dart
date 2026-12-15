import 'dart:io';
import 'package:network_info_plus/network_info_plus.dart';

class NativeNetworkScannerService {
  final NetworkInfo _networkInfo = NetworkInfo();

  Future<Map<String, dynamic>> scanSubnetPorts() async {
    final wifiName = await _networkInfo.getWifiName();
    final wifiIp = await _networkInfo.getWifiIP();
    final gatewayIp = await _networkInfo.getWifiGatewayIP();

    final List<Map<String, dynamic>> suspiciousHosts = [];
    if (wifiIp != null && wifiIp.contains('.')) {
      final prefix = wifiIp.substring(0, wifiIp.lastIndexOf('.'));
      final cameraPorts = [554, 8554, 3702, 8080];

      for (int i = 1; i <= 30; i++) {
        final host = '$prefix.$i';
        for (final port in cameraPorts) {
          try {
            final sock = await Socket.connect(
              host,
              port,
              timeout: const Duration(milliseconds: 120),
            );
            sock.destroy();
            suspiciousHosts.add({
              'ip': host,
              'port': port,
              'reason': 'Camera streaming/discovery port $port open',
            });
          } catch (_) {}
        }
      }
    }

    return {
      'wifiName': wifiName ?? 'Unknown Wi-Fi',
      'localIp': wifiIp ?? 'Unavailable',
      'gatewayIp': gatewayIp ?? 'Unavailable',
      'suspiciousHosts': suspiciousHosts,
    };
  }
}
