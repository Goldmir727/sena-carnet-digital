import 'dart:convert';

import '../core/http/api_client.dart';
import 'auth_service.dart';

class ValidationResult {
  const ValidationResult({
    required this.allowed,
    required this.message,
    this.user,
  });

  final bool allowed;
  final String message;
  final Map<String, dynamic>? user;
}

class ValidationService {
  ValidationService({ApiClient? apiClient, AuthService? authService})
    : _apiClient = apiClient ?? ApiClient(),
      _authService = authService ?? AuthService();

  final ApiClient _apiClient;
  final AuthService _authService;

  Future<ValidationResult> validateQr(String qrToken) async {
    final token = await _authService.getToken();
    if (token == null || token.isEmpty) {
      throw Exception('La sesión ha expirado. Inicia sesión nuevamente.');
    }

    final response = await _apiClient.post('/validate/qr', {
      'qr_token': qrToken,
    }, token: token);
    final data = response.body.isNotEmpty
        ? jsonDecode(response.body) as Map<String, dynamic>
        : <String, dynamic>{};

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception(data['detail'] ?? 'No se pudo validar el carnet.');
    }

    return ValidationResult(
      allowed: data['permitido'] == true,
      message:
          data['mensaje'] as String? ??
          'No se recibió el resultado de validación.',
      user: data['usuario'] is Map<String, dynamic>
          ? data['usuario'] as Map<String, dynamic>
          : null,
    );
  }
}
