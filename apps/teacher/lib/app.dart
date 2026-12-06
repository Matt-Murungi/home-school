import 'package:flutter/material.dart';
import 'package:home_school_shared/home_school_shared.dart';

import 'screens.dart';

/// Teacher app root. State lives in Riverpod providers (see shared package).
class TeacherApp extends StatefulWidget {
  const TeacherApp({super.key, this.initialLocation = '/'});

  /// `/` (welcome) when signed out, the first tab when a session was restored.
  final String initialLocation;

  @override
  State<TeacherApp> createState() => _TeacherAppState();
}

class _TeacherAppState extends State<TeacherApp> {
  late final _router = buildAppRouter(
    AppSpec.teacher,
    initialLocation: widget.initialLocation,
    tabBuilder: (context, tab) => switch (tab.path) {
      'today' => const TeacherScheduleTab(todayOnly: true),
      'schedule' => const TeacherScheduleTab(),
      'account' => const TeacherAccountTab(),
      _ => PlaceholderTab(label: tab.label(HsStrings.of(context))),
    },
  );

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => HsApp(router: _router);
}
