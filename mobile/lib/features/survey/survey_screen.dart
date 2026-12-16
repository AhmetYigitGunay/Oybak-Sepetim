// Onur Oybak — Açılış Anketi Ekranı (Duygu–Yemek Tercihleri)
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api_client.dart';

class SurveyScreen extends ConsumerStatefulWidget {
  const SurveyScreen({super.key});

  @override
  ConsumerState<SurveyScreen> createState() => _SurveyScreenState();
}

class _SurveyScreenState extends ConsumerState<SurveyScreen> {
  List<dynamic> _questions = [];
  final Map<int, Set<String>> _selected = {};

  @override
  void initState() {
    super.initState();
    _loadQuestions();
  }

  Future<void> _loadQuestions() async {
    final dio = ref.read(dioClientProvider);
    final resp = await dio.get('/survey/questions');
    setState(() => _questions = resp.data as List<dynamic>);
  }

  Future<void> _saveSurvey() async {
    final dio = ref.read(dioClientProvider);
    final payload = _questions.map((q) {
      final qid = q['id'] as int;
      return {
        'question_id': qid,
        'mood': q['mood'],
        'preferred_categories': (_selected[qid] ?? {}).toList(),
        'avoid_categories': <String>[],
      };
    }).toList();
    await dio.post('/survey', data: {'answers': payload});
    if (mounted) context.go('/recommendations');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Duygu–Yemek Anketi')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          ..._questions.map((q) {
            final qid = q['id'] as int;
            final opts = List<String>.from(q['options_json'] as List);
            final chosen = _selected.putIfAbsent(qid, () => <String>{});
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(q['question_text'] as String, style: const TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      children: opts.map((opt) {
                        final isSel = chosen.contains(opt);
                        return FilterChip(
                          label: Text(opt),
                          selected: isSel,
                          onSelected: (v) => setState(() => v ? chosen.add(opt) : chosen.remove(opt)),
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            );
          }),
          FilledButton(
            onPressed: _saveSurvey,
            child: const Text('Kaydet ve Kara Listeye Geç'),
          ),
        ],
      ),
    );
  }
}
