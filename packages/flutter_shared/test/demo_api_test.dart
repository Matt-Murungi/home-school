import 'package:flutter_test/flutter_test.dart';
import 'package:home_school_shared/home_school_shared.dart';

void main() {
  test('demo login stores a token and returns verified roles', () async {
    final api = FakeApiClient();
    api.stub('POST', '/v1/demo/auth/login', {
      'token': 'token-1',
      'expires_at': '2027-01-01T00:00:00+00:00',
      'user': {
        'id': 'u_parent_demo',
        'name': 'Sarah Nakato',
        'phone': '+256772000001',
        'roles': ['parent'],
      },
    });
    final login = await DemoApi(
      'http://core.test',
      client: api,
    ).login('+256772000001', '123456', 'parent');
    expect(login.token, 'token-1');
    expect(login.roles, ['parent']);
  });

  test('authenticated requests carry the demo bearer token', () async {
    final api = FakeApiClient();
    api.stub('GET', '/v1/demo/sessions', {
      'items': [
        {
          'id': 's1',
          'child': {'id': 'c1', 'name': 'Amani', 'class_level': 'P5'},
          'teacher': {'id': 't1', 'name': 'Ama'},
          'scheduled_start_at': '2026-12-06T09:00:00+00:00',
          'scheduled_end_at': '2026-12-06T10:00:00+00:00',
          'status': 'scheduled',
          'is_substitute': false,
          'handover_available': false,
          'log': null,
          'home': {
            'area': 'Kyanja',
            'directions': 'Blue gate',
            'lat': 0.3,
            'lng': 32.6,
          },
        },
      ],
    });
    final demo = DemoApi('http://core.test', client: api)..token = 'tok';
    final sessions = await demo.sessions();
    expect(sessions.single.childName, 'Amani');
    expect(api.requests.single.headers['Authorization'], 'Bearer tok');
  });

  test('a core error surfaces its code and message', () async {
    final api = FakeApiClient();
    api.stub('POST', '/v1/demo/sessions/s1/log', {
      'error': {
        'code': 'log_exists',
        'message': 'A lesson log has already been submitted',
      },
    }, status: 409);
    final demo = DemoApi('http://core.test', client: api)..token = 'tok';
    await expectLater(
      demo.submitLog(
        's1',
        const SubmitLogRequest(
          clientLogId: 'x',
          topics: [(topicId: 'tp', mastery: 'secure')],
          struggleTagId: null,
          note: '',
          homework: '',
        ),
      ),
      throwsA(
        isA<DemoApiException>()
            .having((e) => e.code, 'code', 'log_exists')
            .having((e) => e.statusCode, 'status', 409),
      ),
    );
  });

  test('catalogue resolves the published version and its topics', () async {
    final api = FakeApiClient();
    api.stub('GET', '/v1/catalogue/curricula', {
      'items': [
        {'id': 'cu', 'name': 'Uganda Primary', 'current_version_id': 'cv'},
      ],
    });
    api.stub('GET', '/v1/catalogue/curricula/cu/current', {
      'version': {'id': 'cv', 'curriculum_id': 'cu'},
    });
    api.stub('GET', '/v1/catalogue/versions/cv/levels', {
      'items': [
        {'id': 'lv', 'code': 'P5', 'name': 'Primary 5'},
      ],
    });
    api.stub('GET', '/v1/catalogue/versions/cv/subjects', {
      'items': [
        {'id': 'sub', 'code': 'MATH', 'name': 'Mathematics'},
      ],
    });
    api.stub('GET', '/v1/catalogue/versions/cv/topics?limit=100', {
      'items': [
        {'id': 'tp', 'title': 'Fractions', 'subject_id': 'sub'},
      ],
    });
    api.stub('GET', '/v1/catalogue/struggle-tags', {
      'items': [
        {'id': 'tag', 'label': 'Fractions'},
      ],
    });
    final cat = await DemoApi('http://core.test', client: api).catalogue();
    expect(cat.versionId, 'cv');
    expect(cat.subjects.single.name, 'Mathematics');
    expect(cat.topics.single.title, 'Fractions');
  });

  test('demo is refused outside dev', () {
    expect(
      () => AppConfig.parse(
        env: 'staging',
        endpoint: 'https://x/v1',
        projectId: 'p',
        coreUrl: 'https://core',
        demo: true,
      ),
      throwsFormatException,
    );
  });
}
