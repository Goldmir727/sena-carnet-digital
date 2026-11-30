import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mobile_app/core/http/api_client.dart';
import 'package:mobile_app/services/auth_service.dart';
import 'package:mobile_app/services/qr_service.dart';

class TestAuth extends AuthService {
  @override
  Future<String?> getToken() async => 'test-session';
}

class TestApi extends ApiClient {
  TestApi(this.active, {this.status = 200});
  final Map<String, dynamic>? active;
  final int status;
  int posts = 0;

  @override
  Future<http.Response> get(
    String path, {
    String? token,
    Map<String, String>? queryParameters,
  }) async {
    expect(path, '/qr/clase/activo');
    expect(queryParameters, {'grupo_id': '7'});
    expect(token, 'test-session');
    return http.Response(jsonEncode(active), status);
  }

  @override
  Future<http.Response> post(
    String path,
    Map<String, dynamic> body, {
    String? token,
  }) async {
    posts++;
    if (path == '/sesiones/') return http.Response('{"id":9}', 201);
    expect(path, '/sesiones/9/qr');
    return http.Response(
      '{"qr_token":"new", "expires_at":"2030-01-01T00:00:00Z"}',
      200,
    );
  }
}

void main() {
  test('reabrir recupera el mismo QR y vencimiento sin crear sesión', () async {
    final active = {
      'sesion_id': 9,
      'qr_token': 'original',
      'expires_at': '2030-01-01T00:00:00Z',
    };
    final api = TestApi(active);
    for (var i = 0; i < 2; i++) {
      final service = QrService(apiClient: api, authService: TestAuth());
      expect(
        await service.generateClassQr(groupId: 7, activity: 'Clase'),
        active,
      );
    }
    expect(api.posts, 0);
  });
  test('error de recuperación no crea una sesión duplicada', () async {
    final api = TestApi(null, status: 500);
    final service = QrService(apiClient: api, authService: TestAuth());
    await expectLater(
      service.generateClassQr(groupId: 7, activity: 'Clase'),
      throwsException,
    );
    expect(api.posts, 0);
  });
  test('sin QR vigente se crea sesión y QR', () async {
    final api = TestApi(null);
    final service = QrService(apiClient: api, authService: TestAuth());
    final value = await service.generateClassQr(groupId: 7, activity: 'Clase');
    expect(value['qr_token'], 'new');
    expect(api.posts, 2);
  });
}
