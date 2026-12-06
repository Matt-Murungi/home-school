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

class ParentHomeTab extends ConsumerStatefulWidget {
  const ParentHomeTab({super.key});

  @override
  ConsumerState<ParentHomeTab> createState() => _ParentHomeTabState();
}

class _ParentHomeTabState extends ConsumerState<ParentHomeTab> {
  late Future<List<ParentChild>> _future = _load();
  bool _adding = false;

  Future<List<ParentChild>> _load() =>
      ref.read(demoGatewayProvider).parentHome();

  void _reload() => setState(() {
    _future = _load();
    _adding = false;
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Home'),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: _reload,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: FutureBuilder<List<ParentChild>>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return _ErrorBox(message: '${snap.error}', onRetry: _reload);
          }
          final children = snap.data ?? const <ParentChild>[];
          if (children.isEmpty || _adding) {
            return AddChildForm(
              onSaved: _reload,
              onCancel: children.isEmpty
                  ? null
                  : () => setState(() => _adding = false),
            );
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              for (final child in children)
                _ChildCard(child: child, onChanged: _reload),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: () => setState(() => _adding = true),
                icon: const Icon(Icons.person_add_alt),
                label: const Text('Add another child'),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _ChildCard extends ConsumerWidget {
  const _ChildCard({required this.child, required this.onChanged});
  final ParentChild child;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = child.nextSession;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(child.name, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 4),
            Text('${child.classLevel} · ${child.school}'),
            const SizedBox(height: 8),
            Card(
              color: Theme.of(context).colorScheme.surfaceContainerHighest,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Enrolment'),
                    Text(child.enrolmentLabel),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            if (child.concerns.isNotEmpty) Text('Concerns: ${child.concerns}'),
            const SizedBox(height: 8),
            if (session == null)
              const Text(
                'Waiting for a tutor to be assigned. Refresh after the admin assigns one.',
              )
            else ...[
              Text(
                session.isSubstitute ? 'Substitute lesson' : 'Next lesson',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              Text('${session.teacherName} · ${kampalaTime(session.start)}'),
              Text('Status: ${session.status}'),
              if (session.status == 'awaiting_confirmation') ...[
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: () async {
                    try {
                      await ref.read(demoGatewayProvider).confirm(session.id);
                      onChanged();
                    } on DemoApiException catch (e) {
                      if (context.mounted) {
                        ScaffoldMessenger.of(context)
                            .showSnackBar(SnackBar(content: Text(e.message)));
                      }
                    }
                  },
                  child: const Text('Confirm attendance'),
                ),
              ],
            ],
            if (child.latestLog != null) ...[
              const SizedBox(height: 12),
              Text(
                'Latest lesson log',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              for (final topic in child.latestLog!.topics)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(topic.title),
                  trailing: MasteryChip(topic.mastery),
                ),
              if (child.latestLog!.homework.isNotEmpty)
                Text('Homework: ${child.latestLog!.homework}'),
            ],
          ],
        ),
      ),
    );
  }
}

class AddChildForm extends ConsumerStatefulWidget {
  const AddChildForm({super.key, required this.onSaved, this.onCancel});
  final VoidCallback onSaved;
  final VoidCallback? onCancel;

  @override
  ConsumerState<AddChildForm> createState() => _AddChildFormState();
}

class _AddChildFormState extends ConsumerState<AddChildForm> {
  final _name = TextEditingController();
  final _school = TextEditingController(text: 'Kyanja Primary');
  final _area = TextEditingController(text: 'Kyanja');
  final _directions = TextEditingController(
    text: 'Blue gate opposite the water tank',
  );
  final _concerns = TextEditingController();
  final _concernNote = TextEditingController();
  late Future<DemoCatalogue> _catalogue = ref
      .read(demoGatewayProvider)
      .catalogue();
  String? _levelId;
  final _subjects = <String>{};
  String _day = 'Saturday';
  String _start = '09:00';
  String _end = '10:00';
  bool _consent = false;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    for (final c in [
      _name,
      _school,
      _area,
      _directions,
      _concerns,
      _concernNote,
    ]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _submit(DemoCatalogue cat) async {
    if (!_consent) {
      setState(() => _error = 'Please acknowledge the child-data consent.');
      return;
    }
    if (_subjects.isEmpty) {
      setState(() => _error = 'Choose at least one subject.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final level = cat.levels.firstWhere((l) => l.id == _levelId);
      await ref
          .read(demoGatewayProvider)
          .addChild(
            AddChildRequest(
              name: _name.text.trim(),
              dateOfBirth: '2015-01-01',
              school: _school.text.trim(),
              classLevel: level.code,
              levelId: level.id,
              curriculumId: cat.curriculumId,
              versionId: cat.versionId,
              subjectIds: _subjects.toList(),
              concerns: _concerns.text
                  .split(',')
                  .map((e) => e.trim())
                  .where((e) => e.isNotEmpty)
                  .toList(),
              concernNote: _concernNote.text.trim(),
              area: _area.text.trim(),
              directions: _directions.text.trim(),
              lat: 0.3612,
              lng: 32.6210,
              day: _day,
              start: _start,
              end: _end,
            ),
          );
      widget.onSaved();
    } on DemoApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<DemoCatalogue>(
      future: _catalogue,
      builder: (context, snap) {
        if (snap.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snap.hasError) {
          return _ErrorBox(
            message: '${snap.error}',
            onRetry: () => setState(
              () => _catalogue = ref.read(demoGatewayProvider).catalogue(),
            ),
          );
        }
        final cat = snap.data!;
        _levelId ??= cat.levels.last.id;
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              'Add your child',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 4),
            const Text('Demo enrolment: active, no payment is taken.'),
            const SizedBox(height: 12),
            TextField(
              controller: _name,
              decoration: const InputDecoration(labelText: 'Child name'),
            ),
            TextField(
              controller: _school,
              decoration: const InputDecoration(labelText: 'School'),
            ),
            DropdownButtonFormField<String>(
              initialValue: _levelId,
              decoration: const InputDecoration(labelText: 'Class'),
              items: [
                for (final l in cat.levels)
                  DropdownMenuItem(value: l.id, child: Text(l.name)),
              ],
              onChanged: (v) => setState(() => _levelId = v),
            ),
            const SizedBox(height: 8),
            const Text('Subjects'),
            for (final s in cat.subjects)
              CheckboxListTile(
                dense: true,
                title: Text(s.name),
                value: _subjects.contains(s.id),
                onChanged: (on) => setState(() {
                  if (on == true) {
                    _subjects.add(s.id);
                  } else {
                    _subjects.remove(s.id);
                  }
                }),
              ),
            TextField(
              controller: _concerns,
              decoration: const InputDecoration(
                labelText: 'Concerns (comma separated)',
              ),
            ),
            TextField(
              controller: _concernNote,
              maxLines: 2,
              decoration: const InputDecoration(
                labelText: 'What should the tutor know?',
              ),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _area,
              decoration: const InputDecoration(labelText: 'Home area'),
            ),
            TextField(
              controller: _directions,
              decoration: const InputDecoration(
                labelText: 'Directions / landmark',
              ),
            ),
            const SizedBox(height: 8),
            DropdownButtonFormField<String>(
              initialValue: _day,
              decoration: const InputDecoration(labelText: 'Preferred day'),
              items: const [
                DropdownMenuItem(value: 'Monday', child: Text('Monday')),
                DropdownMenuItem(value: 'Tuesday', child: Text('Tuesday')),
                DropdownMenuItem(value: 'Wednesday', child: Text('Wednesday')),
                DropdownMenuItem(value: 'Thursday', child: Text('Thursday')),
                DropdownMenuItem(value: 'Friday', child: Text('Friday')),
                DropdownMenuItem(value: 'Saturday', child: Text('Saturday')),
                DropdownMenuItem(value: 'Sunday', child: Text('Sunday')),
              ],
              onChanged: (v) => setState(() => _day = v ?? _day),
            ),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: TextEditingController(text: _start),
                    decoration: const InputDecoration(labelText: 'From'),
                    onChanged: (v) => _start = v,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: TextField(
                    controller: TextEditingController(text: _end),
                    decoration: const InputDecoration(labelText: 'To'),
                    onChanged: (v) => _end = v,
                  ),
                ),
              ],
            ),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              value: _consent,
              onChanged: (v) => setState(() => _consent = v ?? false),
              title: const Text(
                'I consent to Home School storing my child’s learning and contact data for this demo.',
              ),
            ),
            if (_error != null)
              Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            const SizedBox(height: 8),
            FilledButton(
              onPressed: _busy ? null : () => _submit(cat),
              child: Text(_busy ? 'Saving…' : 'Save child and start enrolment'),
            ),
            if (widget.onCancel != null)
              TextButton(
                onPressed: widget.onCancel,
                child: const Text('Cancel'),
              ),
          ],
        );
      },
    );
  }
}

class ParentSessionsTab extends ConsumerStatefulWidget {
  const ParentSessionsTab({super.key});

  @override
  ConsumerState<ParentSessionsTab> createState() => _ParentSessionsTabState();
}

class _ParentSessionsTabState extends ConsumerState<ParentSessionsTab> {
  late Future<List<DemoSession>> _future = _load();

  Future<List<DemoSession>> _load() => ref.read(demoGatewayProvider).sessions();

  void _reload() => setState(() {
    _future = _load();
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Sessions'),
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
                  'No lessons yet. Your tutor will appear here after assignment.',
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
                  _SessionCard(session: s, onChanged: _reload),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _SessionCard extends ConsumerWidget {
  const _SessionCard({required this.session, required this.onChanged});
  final DemoSession session;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Card(
      child: ExpansionTile(
        title: Text('${session.childName} · ${session.teacherName}'),
        subtitle: Text(
          '${kampalaTime(session.start)}\nStatus: ${session.status}'
          '${session.isSubstitute ? ' · substitute' : ''}',
        ),
        childrenPadding: const EdgeInsets.all(16),
        children: [
          if (session.status == 'awaiting_confirmation')
            FilledButton(
              onPressed: () async {
                try {
                  await ref.read(demoGatewayProvider).confirm(session.id);
                  onChanged();
                } on DemoApiException catch (e) {
                  if (context.mounted) {
                    ScaffoldMessenger.of(context)
                        .showSnackBar(SnackBar(content: Text(e.message)));
                  }
                }
              },
              child: const Text('Confirm attendance'),
            ),
          if (session.log == null)
            const Align(
              alignment: Alignment.centerLeft,
              child: Text('No lesson log yet.'),
            )
          else ...[
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                'Lesson log',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
            for (final t in session.log!.topics)
              ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text(t.title),
                trailing: MasteryChip(t.mastery),
              ),
            if (session.log!.note.isNotEmpty)
              Align(
                alignment: Alignment.centerLeft,
                child: Text('Note: ${session.log!.note}'),
              ),
            if (session.log!.homework.isNotEmpty)
              Align(
                alignment: Alignment.centerLeft,
                child: Text('Homework: ${session.log!.homework}'),
              ),
          ],
        ],
      ),
    );
  }
}

class ParentProgressTab extends ConsumerStatefulWidget {
  const ParentProgressTab({super.key});

  @override
  ConsumerState<ParentProgressTab> createState() => _ParentProgressTabState();
}

class _ParentProgressTabState extends ConsumerState<ParentProgressTab> {
  Future<(ParentChild?, DemoProgress?)> _load() async {
    final api = ref.read(demoGatewayProvider);
    final children = await api.parentHome();
    if (children.isEmpty) return (null, null);
    final progress = await api.progress(children.first.id);
    return (children.first, progress);
  }

  late Future<(ParentChild?, DemoProgress?)> _future = _load();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Progress'),
        actions: [
          IconButton(
            onPressed: () => setState(() {
              _future = _load();
            }),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: FutureBuilder<(ParentChild?, DemoProgress?)>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return _ErrorBox(
              message: '${snap.error}',
              onRetry: () => setState(() {
                _future = _load();
              }),
            );
          }
          final (child, progress) = snap.data ?? (null, null);
          if (child == null) {
            return const Center(child: Text('Add a child to see progress.'));
          }
          if (progress == null || progress.items.isEmpty) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text('No learning logged yet for ${child.name}.'),
              ),
            );
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                child.name,
                style: Theme.of(context).textTheme.headlineSmall,
              ),
              const SizedBox(height: 8),
              const Text('Mastery is updated after each lesson log.'),
              const SizedBox(height: 12),
              for (final item in progress.items)
                ListTile(
                  title: Text(item.title),
                  trailing: MasteryChip(item.mastery),
                ),
              if (progress.latestLog != null) ...[
                const Divider(),
                Text(
                  'Latest note',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                Text(progress.latestLog!.note),
                if (progress.latestLog!.homework.isNotEmpty)
                  Text('Homework: ${progress.latestLog!.homework}'),
              ],
            ],
          );
        },
      ),
    );
  }
}

class ParentAccountTab extends ConsumerWidget {
  const ParentAccountTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Account')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const ListTile(
            leading: Icon(Icons.school_outlined),
            title: Text('Home School'),
            subtitle: Text('Demo environment · child data is fictional'),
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
