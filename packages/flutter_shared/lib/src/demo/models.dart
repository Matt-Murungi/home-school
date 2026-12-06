/// Models for the local connected demo. Kept small and explicit: the apps render these records
/// from the same core API the admin uses, so a refresh shows the persisted state.
library;

Map<String, Object?> _map(Object? v) =>
    v is Map ? v.map((k, value) => MapEntry('$k', value)) : const {};
List<Object?> _list(Object? v) => v is List ? v : const [];
String _str(Object? v) => v is String ? v : '';
int _int(Object? v) => v is int ? v : int.tryParse('$v') ?? 0;
DateTime? _date(Object? v) {
  final s = _str(v);
  return s.isEmpty ? null : DateTime.tryParse(s)?.toUtc();
}

class DemoCatalogue {
  const DemoCatalogue({
    required this.curriculumId,
    required this.versionId,
    required this.levels,
    required this.subjects,
    required this.topics,
    required this.struggles,
  });
  final String curriculumId;
  final String versionId;
  final List<DemoLevel> levels;
  final List<DemoSubject> subjects;
  final List<DemoTopic> topics;
  final List<DemoTag> struggles;
}

class DemoLevel {
  const DemoLevel(this.id, this.code, this.name);
  final String id;
  final String code;
  final String name;
}

class DemoSubject {
  const DemoSubject(this.id, this.code, this.name);
  final String id;
  final String code;
  final String name;
}

class DemoTopic {
  const DemoTopic(this.id, this.title, this.subjectId);
  final String id;
  final String title;
  final String subjectId;
}

class DemoTag {
  const DemoTag(this.id, this.label);
  final String id;
  final String label;
}

class DemoSessionLog {
  const DemoSessionLog({
    required this.id,
    required this.topics,
    required this.struggles,
    required this.note,
    required this.homework,
  });
  final String id;
  final List<DemoLoggedTopic> topics;
  final List<String> struggles;
  final String note;
  final String homework;

  factory DemoSessionLog.fromJson(Map<String, Object?> j) => DemoSessionLog(
    id: _str(j['id']),
    topics: [
      for (final t in _list(j['topics']))
        DemoLoggedTopic(
          topicId: _str(_map(t)['topic_id']),
          title: _str(_map(t)['title']),
          mastery: _str(_map(t)['mastery']),
        ),
    ],
    struggles: [for (final s in _list(j['struggles'])) _str(_map(s)['label'])],
    note: _str(j['note']),
    homework: _str(j['homework']),
  );
}

class DemoLoggedTopic {
  const DemoLoggedTopic({
    required this.topicId,
    required this.title,
    required this.mastery,
  });
  final String topicId;
  final String title;
  final String mastery;
}

class DemoHome {
  const DemoHome({
    required this.area,
    required this.directions,
    required this.lat,
    required this.lng,
  });
  final String area;
  final String directions;
  final double lat;
  final double lng;

  factory DemoHome.fromJson(Map<String, Object?> j) => DemoHome(
    area: _str(j['area']),
    directions: _str(j['directions']),
    lat: (j['lat'] as num?)?.toDouble() ?? 0,
    lng: (j['lng'] as num?)?.toDouble() ?? 0,
  );
}

class DemoSession {
  const DemoSession({
    required this.id,
    required this.childId,
    required this.childName,
    required this.classLevel,
    required this.teacherId,
    required this.teacherName,
    required this.start,
    required this.end,
    required this.status,
    required this.isSubstitute,
    required this.locationStatus,
    required this.hasAdultPresent,
    required this.log,
    required this.handoverAvailable,
    required this.home,
  });
  final String id;
  final String childId;
  final String childName;
  final String classLevel;
  final String teacherId;
  final String teacherName;
  final DateTime start;
  final DateTime end;
  final String status;
  final bool isSubstitute;
  final String? locationStatus;
  final bool hasAdultPresent;
  final DemoSessionLog? log;
  final bool handoverAvailable;
  final DemoHome? home;

  factory DemoSession.fromJson(Map<String, Object?> j) {
    final child = _map(j['child']);
    final teacher = _map(j['teacher']);
    final log = _map(j['log']);
    final home = _map(j['home']);
    return DemoSession(
      id: _str(j['id']),
      childId: _str(child['id']),
      childName: _str(child['name']),
      classLevel: _str(child['class_level']),
      teacherId: _str(teacher['id']),
      teacherName: _str(teacher['name']),
      start: _date(j['scheduled_start_at']) ?? DateTime.now().toUtc(),
      end: _date(j['scheduled_end_at']) ?? DateTime.now().toUtc(),
      status: _str(j['status']),
      isSubstitute: j['is_substitute'] == true,
      locationStatus: _str(j['location_status']).isEmpty
          ? null
          : _str(j['location_status']),
      hasAdultPresent: j['has_adult_present'] == true,
      log: log.isEmpty ? null : DemoSessionLog.fromJson(log),
      handoverAvailable: j['handover_available'] == true,
      home: home.isEmpty ? null : DemoHome.fromJson(home),
    );
  }
}

class ParentChild {
  const ParentChild({
    required this.id,
    required this.name,
    required this.classLevel,
    required this.school,
    required this.concerns,
    required this.enrolmentLabel,
    required this.nextSession,
    required this.latestLog,
  });
  final String id;
  final String name;
  final String classLevel;
  final String school;
  final String concerns;
  final String enrolmentLabel;
  final DemoSession? nextSession;
  final DemoSessionLog? latestLog;

  factory ParentChild.fromJson(Map<String, Object?> j) {
    final enrolment = _map(j['enrolment']);
    final next = _map(j['next_session']);
    final log = _map(j['latest_log']);
    return ParentChild(
      id: _str(j['id']),
      name: _str(j['name']),
      classLevel: _str(j['class_level']),
      school: _str(j['school']),
      concerns: _str(j['concerns']),
      enrolmentLabel: _str(enrolment['label']),
      nextSession: next.isEmpty ? null : DemoSession.fromJson(next),
      latestLog: log.isEmpty ? null : DemoSessionLog.fromJson(log),
    );
  }
}

class DemoProgressItem {
  const DemoProgressItem({
    required this.topicId,
    required this.title,
    required this.mastery,
  });
  final String topicId;
  final String title;
  final String mastery;

  factory DemoProgressItem.fromJson(Map<String, Object?> j) => DemoProgressItem(
    topicId: _str(j['topic_id']),
    title: _str(j['title']),
    mastery: _str(j['mastery']),
  );
}

class DemoProgress {
  const DemoProgress({required this.items, required this.latestLog});
  final List<DemoProgressItem> items;
  final DemoSessionLog? latestLog;

  factory DemoProgress.fromJson(Map<String, Object?> j) {
    final log = _map(j['latest_log']);
    return DemoProgress(
      items: [
        for (final item in _list(j['items']))
          DemoProgressItem.fromJson(_map(item)),
      ],
      latestLog: log.isEmpty ? null : DemoSessionLog.fromJson(log),
    );
  }
}

class DemoHandover {
  const DemoHandover({
    required this.id,
    required this.childName,
    required this.priorTopics,
    required this.openStruggles,
    required this.homework,
    required this.focus,
    required this.summary,
    required this.readAt,
  });
  final String id;
  final String childName;
  final List<DemoLoggedTopic> priorTopics;
  final List<String> openStruggles;
  final String homework;
  final String focus;
  final String summary;
  final DateTime? readAt;

  factory DemoHandover.fromJson(Map<String, Object?> j) {
    final child = _map(j['child']);
    return DemoHandover(
      id: _str(j['id']),
      childName: _str(child['name']),
      priorTopics: [
        for (final t in _list(j['prior_topics']))
          DemoLoggedTopic(
            topicId: _str(_map(t)['topic_id']),
            title: _str(_map(t)['title']),
            mastery: _str(_map(t)['mastery']),
          ),
      ],
      openStruggles: [
        for (final s in _list(j['open_struggles'])) _str(_map(s)['label']),
      ],
      homework: _str(j['outstanding_homework']),
      focus: _str(j['suggested_focus']),
      summary: _str(j['summary']),
      readAt: _date(j['read_at']),
    );
  }
}

class AddChildRequest {
  const AddChildRequest({
    required this.name,
    required this.dateOfBirth,
    required this.school,
    required this.classLevel,
    required this.levelId,
    required this.curriculumId,
    required this.versionId,
    required this.subjectIds,
    required this.concerns,
    required this.concernNote,
    required this.area,
    required this.directions,
    required this.lat,
    required this.lng,
    required this.day,
    required this.start,
    required this.end,
  });
  final String name;
  final String dateOfBirth;
  final String school;
  final String classLevel;
  final String levelId;
  final String curriculumId;
  final String versionId;
  final List<String> subjectIds;
  final List<String> concerns;
  final String concernNote;
  final String area;
  final String directions;
  final double lat;
  final double lng;
  final String day;
  final String start;
  final String end;

  Map<String, Object?> toJson() => {
    'name': name,
    'date_of_birth': dateOfBirth,
    'school': school,
    'class_level': classLevel,
    'level_id': levelId,
    'curriculum_id': curriculumId,
    'catalogue_version_id': versionId,
    'subject_ids': subjectIds,
    'concerns': concerns,
    'concern_note': concernNote,
    'home': {
      'label': 'Home',
      'area': area,
      'lat': lat,
      'lng': lng,
      'directions': directions,
    },
    'preferred_slot': {'day': day, 'start': start, 'end': end},
    'consent': {'document': 'child-data', 'version': 1, 'accepted': true},
  };
}

class SubmitLogRequest {
  const SubmitLogRequest({
    required this.clientLogId,
    required this.topics,
    required this.struggleTagId,
    required this.note,
    required this.homework,
  });
  final String clientLogId;
  final List<({String topicId, String mastery})> topics;
  final String? struggleTagId;
  final String note;
  final String homework;

  Map<String, Object?> toJson() => {
    'client_log_id': clientLogId,
    'topics': [
      for (final t in topics) {'topic_id': t.topicId, 'mastery': t.mastery},
    ],
    if (struggleTagId != null) 'struggle_tag_id': struggleTagId,
    'note': note,
    'homework': homework,
  };
}

class DemoLesson {
  const DemoLesson(this.session, {this.created = true});
  final DemoSession session;
  final bool created;
}

int masteryRank(String mastery) => switch (mastery) {
  'secure' => 2,
  'developing' => 1,
  _ => 0,
};

String masteryLabel(String mastery) => switch (mastery) {
  'secure' => 'Secure',
  'developing' => 'Developing',
  _ => 'Not yet',
};

int demoInt(Object? v) => _int(v);
