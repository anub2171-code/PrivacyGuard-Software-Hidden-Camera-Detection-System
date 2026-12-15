import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

class WebViewBridgeScreen extends StatefulWidget {
  final String backendUrl;
  const WebViewBridgeScreen({super.key, required this.backendUrl});

  @override
  State<WebViewBridgeScreen> createState() => _WebViewBridgeScreenState();
}

class _WebViewBridgeScreenState extends State<WebViewBridgeScreen> {
  late final WebViewController _controller;

  @override
  void initState() {
    super.initState();
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..loadRequest(Uri.parse(widget.backendUrl));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('PrivacyGuard Web Dashboard')),
      body: WebViewWidget(controller: _controller),
    );
  }
}
