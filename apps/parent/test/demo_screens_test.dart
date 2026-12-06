import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:home_school_shared/home_school_shared.dart';
import 'package:home_school_parent/screens.dart';

import 'fake_demo.dart';

void main() {
  testWidgets('parent adds the demo child through the form', (tester) async {
    final gateway = FakeDemoGateway();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [demoGatewayProvider.overrideWithValue(gateway)],
        child: const MaterialApp(home: ParentHomeTab()),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Add your child'), findsOneWidget);

    await tester.enterText(
      find.widgetWithText(TextField, 'Child name'),
      'Amani Nakato',
    );
    await tester.scrollUntilVisible(
      find.text('Mathematics'),
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(find.text('Mathematics'));
    await tester.scrollUntilVisible(
      find.byType(CheckboxListTile).last,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    for (var i = 0; i < 8; i++) {
      if (find
          .textContaining('I consent to Home School')
          .evaluate()
          .isNotEmpty) {
        break;
      }
      await tester.drag(find.byType(ListView), const Offset(0, -300));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.textContaining('I consent to Home School'));
    for (var i = 0; i < 8; i++) {
      if (find.text('Save child and start enrolment').evaluate().isNotEmpty) {
        break;
      }
      await tester.drag(find.byType(ListView), const Offset(0, -300));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.text('Save child and start enrolment'));
    await tester.pumpAndSettle();

    expect(gateway.children, hasLength(1));
    expect(find.text('Amani Nakato'), findsOneWidget);
    expect(
      find.text('DEMO — active enrolment, no payment taken'),
      findsOneWidget,
    );
  });

  testWidgets('parent confirms attendance from the lessons list', (
    tester,
  ) async {
    final start = DateTime.utc(2026, 12, 6, 9);
    final session = DemoSession(
      id: 's1',
      childId: 'ch1',
      childName: 'Amani Nakato',
      classLevel: 'P5',
      teacherId: 't1',
      teacherName: 'Ama Okello',
      start: start,
      end: start.add(const Duration(hours: 1)),
      status: 'awaiting_confirmation',
      isSubstitute: false,
      locationStatus: 'valid',
      hasAdultPresent: true,
      log: null,
      handoverAvailable: false,
      home: const DemoHome(
        area: 'Kyanja',
        directions: 'Blue gate',
        lat: 0.36,
        lng: 32.62,
      ),
    );
    final gateway = FakeDemoGateway()..sessionItems = [session];
    await tester.pumpWidget(
      ProviderScope(
        overrides: [demoGatewayProvider.overrideWithValue(gateway)],
        child: const MaterialApp(home: ParentSessionsTab()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.textContaining('Amani Nakato'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Confirm attendance'));
    await tester.pumpAndSettle();
    expect(gateway.sessionItems.first.status, 'confirmed');
  });

  testWidgets('parent progress shows mastery words and the saved note', (
    tester,
  ) async {
    final gateway = FakeDemoGateway()
      ..children = [
        const ParentChild(
          id: 'ch1',
          name: 'Amani Nakato',
          classLevel: 'P5',
          school: 'Kyanja Primary',
          concerns: 'fractions',
          enrolmentLabel: 'DEMO',
          nextSession: null,
          latestLog: null,
        ),
      ]
      ..progressData = const DemoProgress(
        items: [
          DemoProgressItem(
            topicId: 'tp1',
            title: 'Fractions and decimals',
            mastery: 'developing',
          ),
        ],
        latestLog: DemoSessionLog(
          id: 'log1',
          topics: [],
          struggles: [],
          note: 'Used number lines.',
          homework: 'Worksheet 1-6',
        ),
      );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [demoGatewayProvider.overrideWithValue(gateway)],
        child: const MaterialApp(home: ParentProgressTab()),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Fractions and decimals'), findsOneWidget);
    expect(find.text('Developing'), findsOneWidget);
    expect(find.text('Used number lines.'), findsOneWidget);
  });
}
