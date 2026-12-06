import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:home_school_shared/home_school_shared.dart';

String kampalaTime(DateTime utc) {
  final d = utc.toUtc().add(const Duration(hours: 3));
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  final hh = d.hour.toString().padLeft(2, '0');
  final mm = d.minute.toString().padLeft(2, '0');
  return '${days[d.weekday - 1]} ${d.day} ${months[d.month - 1]} $hh:$mm (Kampala)';
}

String masteryLabelOf(String m) => masteryLabel(m);

class MasteryChip extends StatelessWidget {
  const MasteryChip(this.mastery, {super.key});
  final String mastery;

  @override
  Widget build(BuildContext context) {
    final color = switch (mastery) {
      'secure' => Colors.green.shade700,
      'developing' => Colors.orange.shade800,
      _ => Colors.blueGrey,
    };
    return Chip(
      visualDensity: VisualDensity.compact,
      label: Text(masteryLabel(mastery)),
      labelStyle: TextStyle(color: color),
      side: BorderSide(color: color),
      backgroundColor: color.withValues(alpha: 0.08),
    );
  }
}

class TeacherScheduleTab extends ConsumerStatefulWidget {
  const TeacherScheduleTab({super.key, this.todayOnly = false});
  final bool todayOnly;

  @override
  ConsumerState<TeacherScheduleTab> createState() => _TeacherScheduleTabState();
}

class _TeacherScheduleTabState extends ConsumerState<TeacherScheduleTab> {
  late Future<List<DemoSession>> _future = _load();

  Future<List<DemoSession>> _load() => ref.read(demoGatewayProvider).sessions();

  void _reload() => setState(() {
    _future = _load();
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.todayOnly ? 'Today' : 'Schedule'),
        actions: [
          IconButton(onPressed: _reload, icon: const Icon(Icons.refresh)),
        ],
      ),
      body: FutureBuilder<List<DemoSession>>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return _ErrorBox(message: '${snap.error}', onRetry: _reload);
          }
          final items = snap.data ?? const <DemoSession>[];
          if (items.isEmpty) {
            return const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'No lessons assigned yet. An admin assigns a tutor in Matching.',
                ),
              ),
            );
          }
          return RefreshIndicator(
            onRefresh: () async => _reload(),
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                for (final s in items)
                  _TeacherLessonCard(session: s, onChanged: _reload),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _TeacherLessonCard extends ConsumerStatefulWidget {
  const _TeacherLessonCard({required this.session, required this.onChanged});
  final DemoSession session;
  final VoidCallback onChanged;

  @override
  ConsumerState<_TeacherLessonCard> createState() => _TeacherLessonCardState();
}

class _TeacherLessonCardState extends ConsumerState<_TeacherLessonCard> {
  bool _adult = false;
  bool _busy = false;
  String? _error;
  DemoHandover? _handover;

  DemoSession get s => widget.session;

  Future<void> _run(Future<DemoSession> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      widget.onChanged();
    } on DemoApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _openHandover() async {
    try {
      final h = await ref.read(demoGatewayProvider).handover(s.id);
      setState(() => _handover = h);
    } on DemoApiException catch (e) {
      setState(() => _error = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ExpansionTile(
        title: Text('${s.childName} · ${s.classLevel}'),
        subtitle: Text(
          '${kampalaTime(s.start)}\n${s.status}'
          '${s.isSubstitute ? ' · substitute cover' : ''}',
        ),
        childrenPadding: const EdgeInsets.all(16),
        children: [
          if (s.home != null)
            Align(
              alignment: Alignment.centerLeft,
              child: Text('Home: ${s.home!.area} · ${s.home!.directions}'),
            ),
          if (s.locationStatus != null)
            Align(
              alignment: Alignment.centerLeft,
              child: Text('Location: ${s.locationStatus}'),
            ),
          if (s.isSubstitute && s.handoverAvailable)
            Align(
              alignment: Alignment.centerLeft,
              child: OutlinedButton.icon(
                onPressed: _busy ? null : _openHandover,
                icon: const Icon(Icons.swap_horiz),
                label: const Text('Open handover from previous lesson'),
              ),
            ),
          if (_error != null)
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          const SizedBox(height: 8),
          if (s.status == 'scheduled')
            FilledButton(
              onPressed: _busy
                  ? null
                  : () => _run(
                      () => ref
                          .read(demoGatewayProvider)
                          .checkIn(
                            s.id,
                            lat: s.home?.lat ?? 0,
                            lng: s.home?.lng ?? 0,
                          ),
                    ),
              child: const Text('Check in at the family home'),
            ),
          if (s.status == 'checked_in') ...[
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              value: _adult,
              onChanged: _busy
                  ? null
                  : (v) => setState(() => _adult = v ?? false),
              title: const Text('An adult is present'),
            ),
            FilledButton(
              onPressed: _busy || !_adult
                  ? null
                  : () => _run(
                      () => ref
                          .read(demoGatewayProvider)
                          .adultPresent(s.id, true),
                    ),
              child: const Text('Confirm adult present'),
            ),
            OutlinedButton(
              onPressed: _busy || !s.hasAdultPresent
                  ? null
                  : () => _run(
                      () => ref.read(demoGatewayProvider).checkOut(s.id),
                    ),
              child: const Text('Check out and finish lesson'),
            ),
          ],
          if (s.status == 'awaiting_confirmation' || s.status == 'confirmed')
            _LessonLogForm(session: s, onSaved: widget.onChanged),
          if (s.log != null) ...[
            const Divider(),
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                'Saved log',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
            for (final t in s.log!.topics)
              ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text(t.title),
                trailing: MasteryChip(t.mastery),
              ),
          ],
          if (_handover != null) ...[
            const Divider(),
            HandoverView(
              handover: _handover!,
              onMarkRead: () async {
                await ref
                    .read(demoGatewayProvider)
                    .markHandoverRead(_handover!.id);
                if (mounted) {
                  setState(
                    () => _handover = DemoHandover(
                      id: _handover!.id,
                      childName: _handover!.childName,
                      priorTopics: _handover!.priorTopics,
                      openStruggles: _handover!.openStruggles,
                      homework: _handover!.homework,
                      focus: _handover!.focus,
                      summary: _handover!.summary,
                      readAt: DateTime.now().toUtc(),
                    ),
                  );
                }
              },
            ),
          ],
        ],
      ),
    );
  }
}

class _LessonLogForm extends ConsumerStatefulWidget {
  const _LessonLogForm({required this.session, required this.onSaved});
  final DemoSession session;
  final VoidCallback onSaved;

  @override
  ConsumerState<_LessonLogForm> createState() => _LessonLogFormState();
}

class _LessonLogFormState extends ConsumerState<_LessonLogForm> {
  late final Future<DemoCatalogue> _catalogue = ref
      .read(demoGatewayProvider)
      .catalogue();
  final _selected = <String, String>{};
  final _note = TextEditingController();
  final _homework = TextEditingController(
    text: 'Fractions worksheet, questions 1-6.',
  );
  String? _struggle;
  String? _error;
  bool _busy = false;
  late final String _clientLogId =
      'teacher-${DateTime.now().microsecondsSinceEpoch}';
  bool _saved = false;

  @override
  void dispose() {
    _note.dispose();
    _homework.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_selected.isEmpty) {
      setState(() => _error = 'Choose at least one topic.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref
          .read(demoGatewayProvider)
          .submitLog(
            widget.session.id,
            SubmitLogRequest(
              clientLogId: _clientLogId,
              topics: [
                for (final e in _selected.entries)
                  (topicId: e.key, mastery: e.value),
              ],
              struggleTagId: _struggle,
              note: _note.text.trim(),
              homework: _homework.text.trim(),
            ),
          );
      setState(() => _saved = true);
      widget.onSaved();
    } on DemoApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.session.log != null || _saved) {
      return const Align(
        alignment: Alignment.centerLeft,
        child: Text('Lesson log saved. The parent can now see it.'),
      );
    }
    return FutureBuilder<DemoCatalogue>(
      future: _catalogue,
      builder: (context, snap) {
        if (snap.hasError) {
          return Align(
            alignment: Alignment.centerLeft,
            child: Text(
              'Could not load the catalogue: ${snap.error}',
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          );
        }
        if (!snap.hasData) {
          return const Padding(
            padding: EdgeInsets.all(8),
            child: LinearProgressIndicator(),
          );
        }
        final cat = snap.data!;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Divider(),
            Text('Lesson log', style: Theme.of(context).textTheme.titleMedium),
            for (final topic in cat.topics)
              CheckboxListTile(
                key: Key('topic-${topic.id}'),
                dense: true,
                contentPadding: EdgeInsets.zero,
                value: _selected.containsKey(topic.id),
                title: Text(topic.title),
                subtitle: _selected.containsKey(topic.id)
                    ? DropdownButton<String>(
                        value: _selected[topic.id],
                        isDense: true,
                        items: const [
                          DropdownMenuItem(
                            value: 'not_yet',
                            child: Text('Not yet'),
                          ),
                          DropdownMenuItem(
                            value: 'developing',
                            child: Text('Developing'),
                          ),
                          DropdownMenuItem(
                            value: 'secure',
                            child: Text('Secure'),
                          ),
                        ],
                        onChanged: (v) => setState(
                          () => _selected[topic.id] = v ?? 'developing',
                        ),
                      )
                    : null,
                onChanged: (on) => setState(() {
                  if (on == true) {
                    _selected[topic.id] = 'developing';
                  } else {
                    _selected.remove(topic.id);
                  }
                }),
              ),
            DropdownButtonFormField<String>(
              initialValue: _struggle,
              decoration: const InputDecoration(
                labelText: 'Struggle (optional)',
              ),
              items: [
                for (final tag in cat.struggles)
                  DropdownMenuItem(value: tag.id, child: Text(tag.label)),
              ],
              onChanged: (v) => setState(() => _struggle = v),
            ),
            TextField(
              controller: _note,
              maxLines: 2,
              decoration: const InputDecoration(
                labelText: 'Note for the parent',
              ),
            ),
            TextField(
              controller: _homework,
              decoration: const InputDecoration(labelText: 'Homework'),
            ),
            if (_error != null)
              Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            const SizedBox(height: 8),
            Text(
              '${_selected.length} topics selected',
              key: const Key('selected-count'),
            ),
            FilledButton(
              key: const Key('submit-log'),
              onPressed: _busy ? null : _submit,
              child: Text(_busy ? 'Saving…' : 'Submit lesson log'),
            ),
          ],
        );
      },
    );
  }
}

class HandoverView extends StatelessWidget {
  const HandoverView({super.key, required this.handover, this.onMarkRead});
  final DemoHandover handover;
  final Future<void> Function()? onMarkRead;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Handover for ${handover.childName}'),
        const SizedBox(height: 8),
        Text(handover.summary),
        const SizedBox(height: 8),
        Text('Prior topics', style: Theme.of(context).textTheme.titleSmall),
        for (final t in handover.priorTopics)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            title: Text(t.title),
            trailing: MasteryChip(t.mastery),
          ),
        if (handover.openStruggles.isNotEmpty)
          Text('Open struggles: ${handover.openStruggles.join(', ')}'),
        if (handover.homework.isNotEmpty)
          Text('Outstanding homework: ${handover.homework}'),
        Text('Suggested focus: ${handover.focus}'),
        if (handover.readAt == null)
          TextButton(onPressed: onMarkRead, child: const Text('Mark as read'))
        else
          const Text('Marked as read'),
      ],
    );
  }
}

class TeacherAccountTab extends ConsumerWidget {
  const TeacherAccountTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Account')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const ListTile(
            leading: Icon(Icons.school_outlined),
            title: Text('Home School · tutor'),
            subtitle: Text('Demo environment · fictional family'),
          ),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.logout),
            title: const Text('Sign out'),
            onTap: () => ref.read(sessionProvider.notifier).signOut(),
          ),
        ],
      ),
    );
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(message, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          FilledButton(onPressed: onRetry, child: const Text('Try again')),
        ],
      ),
    ),
  );
}
