import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:home_school_shared/home_school_shared.dart';
import 'package:home_school_teacher/screens.dart';

import 'fake_demo.dart';

DemoSession lesson({String status = 'awaiting_confirmation'}) {
  final start = DateTime.utc(2026, 12, 6, 9);
  return DemoSession(
    id: 's1',
    childId: 'ch1',
    childName: 'Amani Nakato',
    classLevel: 'P5',
    teacherId: 'u_teacher_ama',
    teacherName: 'Ama Okello',
    start: start,
    end: start.add(const Duration(hours: 1)),
    status: status,
    isSubstitute: false,
    locationStatus: 'valid',
    hasAdultPresent: true,
    log: null,
    handoverAvailable: false,
    home: const DemoHome(
      area: 'Kyanja',
      directions: 'Blue gate',
      lat: 0.3612,
      lng: 32.621,
    ),
  );
}

void main() {
  testWidgets('teacher submits a lesson log after checkout', (tester) async {
    final gateway = FakeDemoGateway()..sessionItems = [lesson()];
    await tester.pumpWidget(
      ProviderScope(
        overrides: [demoGatewayProvider.overrideWithValue(gateway)],
        child: const MaterialApp(home: TeacherScheduleTab()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.textContaining('Amani Nakato'));
    await tester.pumpAndSettle();
    for (var i = 0; i < 8; i++) {
      if (find.text('Fractions').evaluate().isNotEmpty) break;
      await tester.drag(find.byType(ListView), const Offset(0, -300));
      await tester.pumpAndSettle();
    }
    await tester.ensureVisible(find.byKey(const Key('topic-tp')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('topic-tp')));
    await tester.pumpAndSettle();
    expect(
      tester.widget<CheckboxListTile>(find.byKey(const Key('topic-tp'))).value,
      isTrue,
    );
    expect(find.text('1 topics selected'), findsOneWidget);
    for (var i = 0; i < 8; i++) {
      if (find.text('Submit lesson log').evaluate().isNotEmpty) break;
      await tester.drag(find.byType(ListView), const Offset(0, -300));
      await tester.pumpAndSettle();
    }
    await tester.ensureVisible(find.byKey(const Key('submit-log')));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilledButton>(find.byKey(const Key('submit-log')))
          .onPressed,
      isNotNull,
    );
    await tester.tap(find.byKey(const Key('submit-log')));
    await tester.pumpAndSettle();
    expect(find.text('Choose at least one topic.'), findsNothing);
    expect(gateway.submitLogCalls, 1);
    expect(gateway.sessionItems.first.log, isNotNull);
    await tester.tap(find.textContaining('Amani Nakato'));
    await tester.pumpAndSettle();
    for (var i = 0; i < 8; i++) {
      if (find.text('Saved log').evaluate().isNotEmpty) break;
      await tester.drag(find.byType(ListView), const Offset(0, -300));
      await tester.pumpAndSettle();
    }
    expect(find.text('Saved log'), findsOneWidget);
  });

  testWidgets('handover shows topics, struggles, homework and focus', (
    tester,
  ) async {
    var read = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: HandoverView(
              handover: const DemoHandover(
                id: 'ho1',
                childName: 'Amani Nakato',
                priorTopics: [
                  DemoLoggedTopic(
                    topicId: 'tp1',
                    title: 'Fractions and decimals',
                    mastery: 'developing',
                  ),
                ],
                openStruggles: ['Fractions'],
                homework: 'Worksheet 1-6',
                focus: 'Fractions and decimals',
                summary: 'Amani needs more work on fractions.',
                readAt: null,
              ),
              onMarkRead: () async => read = true,
            ),
          ),
        ),
      ),
    );
    expect(find.text('Fractions and decimals'), findsOneWidget);
    expect(find.text('Developing'), findsOneWidget);
    expect(find.text('Open struggles: Fractions'), findsOneWidget);
    expect(find.text('Outstanding homework: Worksheet 1-6'), findsOneWidget);
    await tester.tap(find.text('Mark as read'));
    await tester.pump();
    expect(read, isTrue);
  });
}
