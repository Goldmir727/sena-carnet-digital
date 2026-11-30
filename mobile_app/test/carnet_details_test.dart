import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_app/models/carnet_details.dart';

void main() {
  test('conserva regional, programa y ficha devueltos por la API', () {
    final carnet = CarnetDetails.fromJson({
      'estado': 'Activo',
      'regional': 'Risaralda',
      'centro_nombre': 'Centro de formación',
      'programa_nombre': 'ADSO',
      'ficha_numero': '3171944',
    });
    expect(carnet.regional, 'Risaralda');
    expect(carnet.programName, 'ADSO');
    expect(carnet.groupNumber, '3171944');
  });
}
