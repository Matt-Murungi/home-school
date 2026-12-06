import 'dart:async';
import 'dart:io';

import '../api/api_client.dart';
import '../api/http_api_client.dart';
import 'demo_gateway.dart';
import 'models.dart';

class DemoApiException implements Exception {
  const DemoApiException(this.statusCode, this.code, this.message);
  final int statusCode;
  final String code;
  final String message;
  @override
  String toString() => 'DemoApiException($statusCode $code: $message)';
}

class DemoLogin {
  const DemoLogin({
    required this.token,
    required this.expiresAt,
    required this.userId,
    required this.name,
    required this.roles,
    this.phone,
    this.email,
  });
  final String token;
  final DateTime expiresAt;
  final String userId;
  final String name;
  final List<String> roles;
  final String? phone;
  final String? email;
}

/// HTTP adapter for `/v1/demo`. The token is the opaque demo bearer token held in the session
/// vault; production apps keep using Appwrite + the A01 OTP flow.
class DemoApi implements DemoGateway {
  DemoApi(
    this.baseUrl, {
    ApiClient? client,
    this.timeout = const Duration(seconds: 15),
  }) : _api = client ?? HttpApiClient(baseUrl);

  final String baseUrl;
  final Duration timeout;
  final ApiClient _api;
  String? token;

  Map<String, String> get _auth =>
      token == null ? const {} : {'Authorization': 'Bearer $token'};

  Future<Map<String, Object?>> _send(
    String method,
    String path, {
    Map<String, Object?>? body,
    bool auth = true,
  }) async {
    final ApiResponse res;
    try {
      res = await _api
          .send(
            ApiRequest(
              method,
              path,
              body: body,
              headers: auth ? _auth : const {},
            ),
          )
          .timeout(timeout);
    } on SocketException {
      throw const DemoApiException(0, 'offline', 'You are offline. Try again.');
    } on TimeoutException {
      throw const DemoApiException(
        0,
        'timeout',
        'The service did not answer. Try again.',
      );
    } on HttpException {
      throw const DemoApiException(
        0,
        'offline',
        'The connection was interrupted. Try again.',
      );
    }
    if (res.statusCode >= 200 && res.statusCode < 300) return res.body;
    final err = res.body['error'];
    final e = err is Map ? err : const {};
    throw DemoApiException(
      res.statusCode,
      e['code'] is String ? e['code'] as String : 'request_failed',
      e['message'] is String ? e['message'] as String : 'The request failed.',
    );
  }

  Future<void> requestCode(String phone) async {
    await _send(
      'POST',
      '/v1/demo/auth/request',
      auth: false,
      body: {'phone': phone},
    );
  }

  Future<DemoLogin> login(String phone, String code, String app) async {
    final body = await _send(
      'POST',
      '/v1/demo/auth/login',
      auth: false,
      body: {'phone': phone, 'code': code, 'app': app},
    );
    return _login(body);
  }

  Future<DemoLogin> adminLogin(String email, String password) async {
    final body = await _send(
      'POST',
      '/v1/demo/auth/admin',
      auth: false,
      body: {'email': email, 'password': password},
    );
    return _login(body);
  }

  DemoLogin _login(Map<String, Object?> body) {
    final user = body['user'] is Map ? body['user'] as Map : const {};
    final tok = body['token'];
    if (tok is! String) {
      throw const DemoApiException(
        500,
        'invalid_response',
        'No demo session was returned.',
      );
    }
    token = tok;
    return DemoLogin(
      token: tok,
      expiresAt:
          DateTime.tryParse('${body['expires_at']}')?.toUtc() ??
          DateTime.now().toUtc().add(const Duration(hours: 8)),
      userId: '${user['id']}',
      name: '${user['name'] ?? ''}',
      roles: [
        if (user['roles'] is List)
          for (final r in user['roles'] as List)
            if (r is String) r,
      ],
      phone: user['phone'] is String ? user['phone'] as String : null,
      email: user['email'] is String ? user['email'] as String : null,
    );
  }

  Future<Map<String, Object?>> me() => _send('GET', '/v1/demo/auth/me');

  Future<void> logout() async {
    try {
      await _send('POST', '/v1/demo/auth/logout');
    } on DemoApiException {
      // Already gone is still signed out locally.
    } finally {
      token = null;
    }
  }

  @override
  Future<DemoCatalogue> catalogue() async {
    final curricula = await _send('GET', '/v1/catalogue/curricula');
    final items = curricula['items'] is List
        ? curricula['items'] as List
        : const [];
    if (items.isEmpty) {
      throw const DemoApiException(
        404,
        'no_catalogue',
        'No curriculum is published yet.',
      );
    }
    final first = items.first as Map;
    final curriculumId = '${first['id']}';
    final current = await _send(
      'GET',
      '/v1/catalogue/curricula/$curriculumId/current',
    );
    final version = current['version'] is Map
        ? current['version'] as Map
        : current;
    final versionId = '${version['id']}';
    final levels = await _send(
      'GET',
      '/v1/catalogue/versions/$versionId/levels',
    );
    final subjects = await _send(
      'GET',
      '/v1/catalogue/versions/$versionId/subjects',
    );
    final topics = await _send(
      'GET',
      '/v1/catalogue/versions/$versionId/topics?limit=100',
    );
    final tags = await _send('GET', '/v1/catalogue/struggle-tags', auth: true);
    List<Object?> list(Object? v) => v is List ? v : const [];
    return DemoCatalogue(
      curriculumId: curriculumId,
      versionId: versionId,
      levels: [
        for (final l in list(levels['items']))
          DemoLevel('${(l as Map)['id']}', '${l['code']}', '${l['name']}'),
      ],
      subjects: [
        for (final s in list(subjects['items']))
          DemoSubject('${(s as Map)['id']}', '${s['code']}', '${s['name']}'),
      ],
      topics: [
        for (final t in list(topics['items']))
          DemoTopic(
            '${(t as Map)['id']}',
            '${t['title']}',
            '${t['subject_id']}',
          ),
      ],
      struggles: [
        for (final t in list(tags['items']))
          DemoTag('${(t as Map)['id']}', '${t['label']}'),
      ],
    );
  }

  @override
  Future<List<ParentChild>> parentHome() async {
    final body = await _send('GET', '/v1/demo/parent/home');
    return [
      for (final c
          in (body['children'] is List ? body['children'] as List : const []))
        ParentChild.fromJson((c as Map).cast<String, Object?>()),
    ];
  }

  @override
  Future<ParentChild> addChild(AddChildRequest request) async {
    final body = await _send(
      'POST',
      '/v1/demo/children',
      body: request.toJson(),
    );
    final child = body['child'] is Map ? body['child'] as Map : const {};
    return ParentChild.fromJson({
      ...child.cast<String, Object?>(),
      'next_session': null,
      'latest_log': null,
    });
  }

  @override
  Future<List<DemoSession>> sessions() async {
    final body = await _send('GET', '/v1/demo/sessions');
    return [
      for (final s
          in (body['items'] is List ? body['items'] as List : const []))
        DemoSession.fromJson((s as Map).cast<String, Object?>()),
    ];
  }

  @override
  Future<DemoSession> session(String id) async {
    final body = await _send('GET', '/v1/demo/sessions/$id');
    return DemoSession.fromJson(
      (body['session'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoSession> confirm(String id) async {
    final body = await _send('POST', '/v1/demo/sessions/$id/confirm', body: {});
    return DemoSession.fromJson(
      (body['session'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoSession> checkIn(
    String id, {
    required double lat,
    required double lng,
  }) async {
    final body = await _send(
      'POST',
      '/v1/demo/sessions/$id/check-in',
      body: {'lat': lat, 'lng': lng, 'accuracy_m': 10},
    );
    return DemoSession.fromJson(
      (body['session'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoSession> adultPresent(String id, bool present) async {
    final body = await _send(
      'POST',
      '/v1/demo/sessions/$id/adult-present',
      body: {'present': present},
    );
    return DemoSession.fromJson(
      (body['session'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoSession> checkOut(String id) async {
    final body = await _send(
      'POST',
      '/v1/demo/sessions/$id/check-out',
      body: {},
    );
    return DemoSession.fromJson(
      (body['session'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoSessionLog> submitLog(String id, SubmitLogRequest request) async {
    final body = await _send(
      'POST',
      '/v1/demo/sessions/$id/log',
      body: request.toJson(),
    );
    return DemoSessionLog.fromJson(
      (body['log'] as Map).cast<String, Object?>(),
    );
  }

  @override
  Future<DemoProgress> progress(String childId) async {
    final body = await _send('GET', '/v1/demo/children/$childId/progress');
    return DemoProgress.fromJson(body);
  }

  @override
  Future<DemoHandover> handover(String sessionId) async {
    final body = await _send('GET', '/v1/demo/sessions/$sessionId/handover');
    return DemoHandover.fromJson(body);
  }

  @override
  Future<void> markHandoverRead(String handoverId) async {
    await _send('POST', '/v1/demo/handovers/$handoverId/read', body: {});
  }
}
