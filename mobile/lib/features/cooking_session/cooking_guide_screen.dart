// Yunus Emre Çatakkaya — İnteraktif Adım Adım Rehber Ekranı (İlerleme, Zamanlayıcı, Soru Sor)
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/api_client.dart';

class CookingGuideScreen extends ConsumerStatefulWidget {
  final int recipeId;
  const CookingGuideScreen({super.key, required this.recipeId});

  @override
  ConsumerState<CookingGuideScreen> createState() => _CookingGuideScreenState();
}

class _CookingGuideScreenState extends ConsumerState<CookingGuideScreen> {
  Map<String, dynamic>? _session;
  final _askCtrl = TextEditingController();
  Timer? _timer;
  int _remainingSec = 0;

  @override
  void initState() {
    super.initState();
    _startSession();
  }

  @override
  void dispose() {
    _timer?.cancel();
    _askCtrl.dispose();
    super.dispose();
  }

  Future<void> _startSession() async {
    final resp = await ref.read(dioClientProvider).post('/cooking-sessions', data: {
      'recipe_id': widget.recipeId,
    });
    _applySession(resp.data as Map<String, dynamic>);
  }

  void _applySession(Map<String, dynamic> data) {
    _timer?.cancel();
    setState(() {
      _session = data;
      _remainingSec = (data['timer_sec'] as int?) ?? 0;
    });
  }

  Future<void> _stepAction(String dir) async {
    final sid = _session!['session_id'];
    final resp = await ref.read(dioClientProvider).post('/cooking-sessions/$sid/$dir');
    _applySession(resp.data as Map<String, dynamic>);
  }

  Future<void> _askQuestion() async {
    final q = _askCtrl.text.trim();
    if (q.isEmpty || _session == null) return;
    final sid = _session!['session_id'];
    final resp = await ref.read(dioClientProvider).post('/cooking-sessions/$sid/ask', data: {'question': q});
    _askCtrl.clear();
    final updated = Map<String, dynamic>.from(_session!);
    updated['qa_history'] = resp.data['qa_history'] as List<dynamic>;
    setState(() => _session = updated);
  }

  void _toggleTimer() {
    if (_timer?.isActive ?? false) {
      _timer?.cancel();
      setState(() {});
      return;
    }
    _timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (_remainingSec > 0) {
        setState(() => _remainingSec--);
      } else {
        t.cancel();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final cs = _session;
    if (cs == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));

    final cur = cs['current_step'] as int;
    final tot = cs['total_steps'] as int;
    final ings = (cs['ingredients'] as List<dynamic>?) ?? [];
    final qa = cs['qa_history'] as List<dynamic>;

    return Scaffold(
      appBar: AppBar(title: Text('${cs['recipe_title']} ($cur/$tot)')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            LinearProgressIndicator(value: cur / tot),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Text(cs['friendly_narration'] as String, style: const TextStyle(fontSize: 16)),
              ),
            ),
            if ((cs['timer_sec'] as int?) != null)
              ListTile(
                title: Text('Sayaç: ${_remainingSec ~/ 60}:${(_remainingSec % 60).toString().padLeft(2, '0')}'),
                trailing: OutlinedButton(onPressed: _toggleTimer, child: const Text('Başlat / Duraklat')),
              ),
            Row(
              children: [
                Expanded(child: OutlinedButton(onPressed: () => _stepAction('prev'), child: const Text('Önceki'))),
                const SizedBox(width: 12),
                Expanded(child: FilledButton(onPressed: () => _stepAction('next'), child: const Text('Sonraki Adım'))),
              ],
            ),
            if (ings.isNotEmpty) ...[
              const SizedBox(height: 12),
              const Text('Malzemeler', style: TextStyle(fontWeight: FontWeight.bold)),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: ings
                    .map((i) => Chip(label: Text('${i['name']}: ${i['quantity']} ${i['unit']}')))
                    .toList(),
              ),
            ],
            const Divider(height: 24),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _askCtrl,
                    decoration: const InputDecoration(hintText: 'Şefe bu adım hakkında soru sor...'),
                  ),
                ),
                IconButton(icon: const Icon(Icons.send), onPressed: _askQuestion),
              ],
            ),
            Expanded(
              child: ListView.builder(
                itemCount: qa.length,
                itemBuilder: (c, i) {
                  final row = qa[i];
                  return ListTile(
                    title: Text('S: ${row['question']}'),
                    subtitle: Text('C: ${row['answer']}'),
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }
}
