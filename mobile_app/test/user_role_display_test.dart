import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_app/models/user.dart';

void main() {
  test('muestra Docente como Instructor sin cambiar el rol interno', () {
    final user = User.fromJson({'id': 1, 'role': 'Docente'});

    expect(user.role, 'Docente');
    expect(user.displayRole, 'Instructor');
  });
}
