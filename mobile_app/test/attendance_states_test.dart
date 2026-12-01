import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mobile_app/core/http/api_client.dart';
import 'package:mobile_app/services/attendance_service.dart';
import 'package:mobile_app/services/auth_service.dart';

class TestAuth extends AuthService {
  @override
  Future<String?> getToken() async => 'test-session';
}

class TestApi extends ApiClient {
  String? putPath;
  Map<String, dynamic>? putBody;

  @override
  Future<http.Response> post(
    String path,
    Map<String, dynamic> body, {
    String? token,
  }) async {
    expect(path, '/asistencia/escanear');
    expect(body, {'qr_token': 'late-token'});
    expect(token, 'test-session');
    return http.Response('{"id":1,"estado":"tarde"}', 201);
  }

  @override
  Future<http.Response> put(
    String path,
    Map<String, dynamic> body, {
    String? token,
  }) async {
    putPath = path;
    putBody = body;
    expect(token, 'test-session');
    return http.Response('{"detail":"ok"}', 200);
  }
}

void main() {
  test('el escaneo tardío informa llegada tarde', () async {
    final service = AttendanceService(
      apiClient: TestApi(),
      authService: TestAuth(),
    );
    final result = await service.validateQr('late-token');
    expect(result.success, isTrue);
    expect(result.message, 'Asistencia registrada como llegada tarde.');
  });

  test('la excusa se envía a la sesión y aprendiz correctos', () async {
    final api = TestApi();
    final service = AttendanceService(apiClient: api, authService: TestAuth());
    await service.justifyAbsence(
      sessionId: 9,
      userId: 30,
      motivo: 'Cita médica',
    );
    expect(api.putPath, '/sesiones/9/asistencias/30/excusa');
    expect(api.putBody, {'motivo': 'Cita médica'});
  });
}
