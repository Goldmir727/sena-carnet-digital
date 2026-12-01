import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../services/validation_service.dart';

class ValidatorScanScreen extends StatefulWidget {
  const ValidatorScanScreen({super.key});

  @override
  State<ValidatorScanScreen> createState() => _ValidatorScanScreenState();
}

class _ValidatorScanScreenState extends State<ValidatorScanScreen> {
  final MobileScannerController _scannerController = MobileScannerController();
  final ValidationService _validationService = ValidationService();

  bool _isScanning = true;
  bool _isValidating = false;
  ValidationResult? _result;
  String? _error;

  @override
  void dispose() {
    _scannerController.dispose();
    super.dispose();
  }

  Future<void> _validate(String qrToken) async {
    if (_isValidating || qrToken.trim().isEmpty) return;

    setState(() {
      _isScanning = false;
      _isValidating = true;
      _error = null;
      _result = null;
    });
    await _scannerController.stop();

    try {
      final result = await _validationService.validateQr(qrToken.trim());
      if (!mounted) return;
      setState(() => _result = result);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _isValidating = false);
    }
  }

  Future<void> _scanAgain() async {
    setState(() {
      _result = null;
      _error = null;
      _isScanning = true;
    });
    await _scannerController.start();
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    final accent = _error != null || result?.allowed == false
        ? Colors.red.shade700
        : const Color(0xFF0F7A4D);
    final userName = [
      result?.user?['nombres'],
      result?.user?['apellidos'],
    ].whereType<String>().where((part) => part.isNotEmpty).join(' ');

    return Scaffold(
      backgroundColor: const Color(0xFFF3F6F4),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Text(
            'Escanear carnet',
            style: TextStyle(
              color: Color(0xFF17212B),
              fontSize: 22,
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 8),
          const Text(
            'Escanea el código QR del carnet para registrar el ingreso al centro de formación.',
            style: TextStyle(color: Color(0xFF5F6B66)),
          ),
          const SizedBox(height: 20),
          ClipRRect(
            borderRadius: BorderRadius.circular(18),
            child: SizedBox(
              height: 320,
              child: _isScanning
                  ? Stack(
                      fit: StackFit.expand,
                      children: [
                        MobileScanner(
                          controller: _scannerController,
                          onDetect: (capture) {
                            final code = capture.barcodes
                                .map((barcode) => barcode.rawValue)
                                .whereType<String>()
                                .firstWhere(
                                  (value) => value.trim().isNotEmpty,
                                  orElse: () => '',
                                );
                            if (code.isNotEmpty) _validate(code);
                          },
                        ),
                        IgnorePointer(
                          child: Center(
                            child: Container(
                              width: 230,
                              height: 230,
                              decoration: BoxDecoration(
                                border: Border.all(
                                  color: const Color(0xFF0F7A4D),
                                  width: 3,
                                ),
                                borderRadius: BorderRadius.circular(18),
                              ),
                            ),
                          ),
                        ),
                      ],
                    )
                  : Container(
                      color: Colors.white,
                      alignment: Alignment.center,
                      child: _isValidating
                          ? const CircularProgressIndicator(
                              color: Color(0xFF0F7A4D),
                            )
                          : Icon(
                              result?.allowed == true
                                  ? Icons.verified_user_outlined
                                  : Icons.qr_code_2,
                              size: 96,
                              color: result == null
                                  ? const Color(0xFF17212B)
                                  : accent,
                            ),
                    ),
            ),
          ),
          if (result != null || _error != null) ...[
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: accent.withValues(alpha: 0.1),
                border: Border.all(color: accent.withValues(alpha: 0.35)),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    result?.allowed == true
                        ? Icons.check_circle
                        : Icons.error_outline,
                    color: accent,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          result?.allowed == true
                              ? 'Ingreso permitido'
                              : 'No se pudo permitir el ingreso',
                          style: TextStyle(
                            color: accent,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          _error ?? result?.message ?? '',
                          style: TextStyle(color: accent),
                        ),
                        if (userName.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          Text(
                            userName,
                            style: TextStyle(
                              color: accent,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: _isValidating ? null : _scanAgain,
            icon: const Icon(Icons.qr_code_scanner),
            label: const Text('Escanear siguiente carnet'),
            style: FilledButton.styleFrom(
              backgroundColor: const Color(0xFF0F7A4D),
              minimumSize: const Size.fromHeight(50),
            ),
          ),
        ],
      ),
    );
  }
}
