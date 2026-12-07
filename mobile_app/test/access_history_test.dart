import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mobile_app/models/access_record.dart';
import 'package:mobile_app/screens/access_history_screen.dart';
import 'package:mobile_app/services/access_history_service.dart';

class _FakeAccessHistoryService extends AccessHistoryService {
  _FakeAccessHistoryService(this.records);

  final List<AccessRecord> records;

  @override
  Future<List<AccessRecord>> getMine({DateTime? desde, DateTime? hasta}) async {
    return records;
  }
}

void main() {
  testWidgets('tocar un acceso muestra sus detalles', (tester) async {
    final service = _FakeAccessHistoryService([
      AccessRecord(
        id: 58,
        movement: 'Entrada',
        day: '2026-12-07',
        time: '10:30',
        center: 'Entrada principal',
        timestamp: DateTime(2026, 12, 7, 10, 30, 45),
      ),
    ]);

    await tester.pumpWidget(
      MaterialApp(home: AccessHistoryScreen(service: service)),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Entrada principal'));
    await tester.pumpAndSettle();

    expect(find.text('Detalle del acceso'), findsOneWidget);
    expect(find.text('Centro o ubicación'), findsOneWidget);
    expect(find.text('07/12/2026'), findsOneWidget);
    expect(find.text('10:30:45'), findsOneWidget);
    expect(find.text('#58'), findsOneWidget);
  });
}
