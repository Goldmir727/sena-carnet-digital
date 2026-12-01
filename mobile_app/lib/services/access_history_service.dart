import 'dart:convert';

import '../core/http/api_client.dart';
import '../models/access_record.dart';
import 'auth_service.dart';

class AccessHistoryService {
  AccessHistoryService({ApiClient? apiClient, AuthService? authService})
    : _apiClient = apiClient ?? ApiClient(),
      _authService = authService ?? AuthService();

  final ApiClient _apiClient;
  final AuthService _authService;

  Future<List<AccessRecord>> getMine({DateTime? desde, DateTime? hasta}) async {
    final token = await _authService.getToken();
    if (token == null || token.isEmpty) {
      throw Exception('La sesión ha expirado.');
    }

    final response = await _apiClient.get(
      '/validate/access-history/me',
      token: token,
      queryParameters: {
        if (desde != null) 'desde': _date(desde),
        if (hasta != null) 'hasta': _date(hasta),
      },
    );
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final data = response.body.isNotEmpty
          ? jsonDecode(response.body) as Map<String, dynamic>
          : <String, dynamic>{};
      throw Exception(
        data['detail'] ?? 'No se pudo cargar el historial de accesos.',
      );
    }
    final data = jsonDecode(response.body) as List<dynamic>;
    return data
        .whereType<Map<String, dynamic>>()
        .map(AccessRecord.fromJson)
        .toList();
  }

  String _date(DateTime value) =>
      '${value.year.toString().padLeft(4, '0')}-'
      '${value.month.toString().padLeft(2, '0')}-'
      '${value.day.toString().padLeft(2, '0')}';
}
