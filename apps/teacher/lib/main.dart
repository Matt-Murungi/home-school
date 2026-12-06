import 'dart:io' show Platform;

import 'package:appwrite/appwrite.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:home_school_shared/home_school_shared.dart';

import 'app.dart';

// Run with e.g.
// flutter run --dart-define=HS_ENV=staging \
//   --dart-define=HS_APPWRITE_ENDPOINT=https://<host>/v1 \
//   --dart-define=HS_APPWRITE_PROJECT=<project-id> \
//   --dart-define=HS_CORE_URL=https://<core-service-host>
// Only public, non-secret values are ever passed.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final config = AppConfig.fromEnvironment();
  final AuthService auth;
  final DemoApi? demoApi;
  if (config.demo) {
    demoApi = DemoApi(config.coreUrl);
    auth = DemoAuthService(demoApi, AppRole.teacher);
  } else {
    demoApi = null;
    final client = Client()
      ..setEndpoint(config.endpoint)
      ..setProject(config.projectId);
    auth = AppwriteAuthService(
      client,
      otp: CoreOtpApi(
        HttpApiClient(config.coreUrl),
        role: AppRole.teacher,
        platform: Platform.operatingSystem,
      ),
    );
  }
  // The guarded router restores (and extends) the stored session behind a splash
  // screen and picks the screen from the account's roles (A03): no protected
  // screen is built before the role is known, so no start location is chosen here.
  final db = await openAppDatabase();
  runApp(
    ProviderScope(
      overrides: [
        appConfigProvider.overrideWithValue(config),
        authServiceProvider.overrideWithValue(auth),
        offlineQueueProvider.overrideWithValue(OfflineQueue(db)),
        if (demoApi != null) demoGatewayProvider.overrideWithValue(demoApi),
      ],
      child: const TeacherApp(),
    ),
  );
}
