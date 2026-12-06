import 'dart:io';

import '../auth/auth_service.dart';
import '../auth/otp_models.dart';
import '../auth/phone.dart';
import '../auth/roles.dart';
import '../auth/session_store.dart';
import 'demo_api.dart';

/// Local connected-demo auth: seeded phone accounts, fixed demo code, opaque core token stored in
/// the same encrypted vault as the production session. Selected only by `HS_DEMO=1` in dev.
class DemoAuthService implements AuthService {
  DemoAuthService(
    this.api,
    AppRole role, {
    SessionVault? vault,
    DateTime Function()? clock,
  }) : _role = role,
       _vault = vault ?? SessionVault(const FlutterSecureKeyValueStore()),
       _now = clock ?? DateTime.now;

  final DemoApi api;
  final AppRole _role;
  final SessionVault _vault;
  final DateTime Function() _now;

  @override
  Future<AuthSession?> currentSession() => refreshSession();

  @override
  Future<AuthSession> signIn(String email, String password) async {
    throw const AuthException('Use the phone sign-in for the demo apps.');
  }

  @override
  Future<void> signOut() async {
    await api.logout();
    await _vault.clear();
  }

  @override
  Future<OtpRequestResult> requestOtp(String phoneE164) async {
    try {
      await api.requestCode(phoneE164);
      return const OtpRequestResult(
        resendAfter: Duration(seconds: 0),
        expiresIn: Duration(minutes: 60),
      );
    } on DemoApiException catch (e) {
      if (e.statusCode == 404) {
        throw const OtpException(OtpFailure.unknown);
      }
      if (e.code == 'offline') {
        throw const OtpException(OtpFailure.offline);
      }
      throw const OtpException(OtpFailure.serverUnavailable);
    }
  }

  @override
  Future<AuthSession> verifyOtp(String phoneE164, String code) async {
    try {
      final login = await api.login(phoneE164, code, _role.name);
      await _save(login, phoneE164);
      return _session(login, phoneE164);
    } on DemoApiException catch (e) {
      if (e.statusCode == 401) {
        throw const OtpException(OtpFailure.wrongCode);
      }
      if (e.statusCode == 403) {
        throw const OtpException(OtpFailure.staffAccount);
      }
      if (e.code == 'offline') {
        throw const OtpException(OtpFailure.offline);
      }
      throw const OtpException(OtpFailure.serverUnavailable);
    } on SocketException {
      throw const OtpException(OtpFailure.offline);
    }
  }

  @override
  Future<AuthSession?> refreshSession() async {
    final stored = await _vault.load();
    if (stored == null) return null;
    if (!stored.expiresAt.isAfter(_now())) {
      await _vault.clear();
      return null;
    }
    api.token = stored.secret;
    try {
      final me = await api.me();
      final roles = [
        if (me['roles'] is List)
          for (final r in me['roles'] as List)
            if (r is String) r,
      ];
      final session = AuthSession(
        userId: '${me['id'] ?? stored.userId}',
        phoneMasked: stored.phoneMasked,
        expiresAt: stored.expiresAt,
        labels: roles,
        status: AccountStatus.active,
      );
      await _vault.save(
        StoredSession(
          userId: session.userId,
          sessionId: stored.sessionId,
          expiresAt: stored.expiresAt,
          phoneMasked: stored.phoneMasked,
          secret: stored.secret,
          labels: roles,
          status: 'active',
        ),
      );
      return session;
    } on DemoApiException catch (e) {
      if (e.statusCode == 401) {
        await _vault.clear();
        return null;
      }
      return _sessionFromStored(stored);
    } on SocketException {
      return _sessionFromStored(stored);
    }
  }

  AuthSession _sessionFromStored(StoredSession s) => AuthSession(
    userId: s.userId,
    phoneMasked: s.phoneMasked,
    expiresAt: s.expiresAt,
    labels: s.labels ?? const [],
    status: AccountStatus.active,
  );

  AuthSession _session(DemoLogin login, String phone) => AuthSession(
    userId: login.userId,
    phoneMasked: maskPhone(phone),
    expiresAt: login.expiresAt,
    isNewUser: false,
    labels: login.roles,
    status: AccountStatus.active,
  );

  Future<void> _save(DemoLogin login, String phone) => _vault.save(
    StoredSession(
      userId: login.userId,
      sessionId: login.token,
      expiresAt: login.expiresAt,
      phoneMasked: maskPhone(phone),
      secret: login.token,
      labels: login.roles,
      status: 'active',
    ),
  );
}
