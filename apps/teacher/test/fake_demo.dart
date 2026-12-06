import 'package:home_school_shared/home_school_shared.dart';

/// In-memory gateway for widget tests. Only the methods a test uses return data; the rest throw.
class FakeDemoGateway implements DemoGateway {
  List<ParentChild> children = [];
  List<DemoSession> sessionItems = [];
  DemoProgress progressData = const DemoProgress(items: [], latestLog: null);
  DemoCatalogue? catalogueData;
  DemoHandover? handoverData;
  int submitLogCalls = 0;

  @override
  Future<DemoCatalogue> catalogue() async =>
      catalogueData ??
      const DemoCatalogue(
        curriculumId: 'cu',
        versionId: 'cv',
        levels: [DemoLevel('lv', 'P5', 'Primary 5')],
        subjects: [DemoSubject('sub', 'MATH', 'Mathematics')],
        topics: [DemoTopic('tp', 'Fractions', 'sub')],
        struggles: [DemoTag('tag', 'Fractions')],
      );

  @override
  Future<List<ParentChild>> parentHome() async => children;

  @override
  Future<ParentChild> addChild(AddChildRequest request) async {
    final child = ParentChild(
      id: 'ch1',
      name: request.name,
      classLevel: request.classLevel,
      school: request.school,
      concerns: request.concerns.join(', '),
      enrolmentLabel: 'DEMO — active enrolment, no payment taken',
      nextSession: null,
      latestLog: null,
    );
    children = [...children, child];
    return child;
  }

  @override
  Future<List<DemoSession>> sessions() async => sessionItems;

  @override
  Future<DemoSession> session(String id) async =>
      sessionItems.firstWhere((s) => s.id == id);

  @override
  Future<DemoSession> confirm(String id) async {
    final s = await session(id);
    final updated = DemoSession(
      id: s.id,
      childId: s.childId,
      childName: s.childName,
      classLevel: s.classLevel,
      teacherId: s.teacherId,
      teacherName: s.teacherName,
      start: s.start,
      end: s.end,
      status: 'confirmed',
      isSubstitute: s.isSubstitute,
      locationStatus: s.locationStatus,
      hasAdultPresent: s.hasAdultPresent,
      log: s.log,
      handoverAvailable: s.handoverAvailable,
      home: s.home,
    );
    sessionItems = [
      for (final item in sessionItems) item.id == id ? updated : item,
    ];
    return updated;
  }

  @override
  Future<DemoSession> checkIn(
    String id, {
    required double lat,
    required double lng,
  }) async => session(id);

  @override
  Future<DemoSession> adultPresent(String id, bool present) async =>
      session(id);

  @override
  Future<DemoSession> checkOut(String id) async => session(id);

  @override
  Future<DemoSessionLog> submitLog(String id, SubmitLogRequest request) async {
    submitLogCalls++;
    final log = DemoSessionLog(
      id: 'log1',
      topics: [
        for (final t in request.topics)
          DemoLoggedTopic(
            topicId: t.topicId,
            title: t.topicId,
            mastery: t.mastery,
          ),
      ],
      struggles: const [],
      note: request.note,
      homework: request.homework,
    );
    final s = await session(id);
    final updated = DemoSession(
      id: s.id,
      childId: s.childId,
      childName: s.childName,
      classLevel: s.classLevel,
      teacherId: s.teacherId,
      teacherName: s.teacherName,
      start: s.start,
      end: s.end,
      status: s.status,
      isSubstitute: s.isSubstitute,
      locationStatus: s.locationStatus,
      hasAdultPresent: s.hasAdultPresent,
      log: log,
      handoverAvailable: s.handoverAvailable,
      home: s.home,
    );
    sessionItems = [
      for (final item in sessionItems) item.id == id ? updated : item,
    ];
    return log;
  }

  @override
  Future<DemoProgress> progress(String childId) async => progressData;

  @override
  Future<DemoHandover> handover(String sessionId) async {
    final h = handoverData;
    if (h == null) {
      throw const DemoApiException(404, 'no_handover', 'No handover');
    }
    return h;
  }

  @override
  Future<void> markHandoverRead(String handoverId) async {}
}
