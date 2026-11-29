// Ali Efe Ayhan — Tarif Arama & AI Öneri Ekranı (+ Ahmet'in Eksik Maliyet Bileşeni)
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api_client.dart';

class RecommendationScreen extends ConsumerStatefulWidget {
  const RecommendationScreen({super.key});

  @override
  ConsumerState<RecommendationScreen> createState() => _RecommendationScreenState();
}

class _RecommendationScreenState extends ConsumerState<RecommendationScreen> {
  final List<String> _pantry = ['Yumurta', 'Domates', 'Yeşil Biber', 'Tereyağı'];
  final _ingCtrl = TextEditingController();
  final _budgetCtrl = TextEditingController(text: '60');
  int _mode = 1;
  String _mood = 'mutlu';
  List<dynamic> _results = [];

  Future<void> _fetchRecommendations() async {
    final dio = ref.read(dioClientProvider);
    final resp = await dio.post('/recommendations', data: {
      'available_ingredients': _pantry,
      'mode': _mode,
      'budget_tl': _mode == 2 ? double.tryParse(_budgetCtrl.text) : null,
      'mood': _mood,
      'top_k': 5,
    });
    setState(() => _results = resp.data['recommendations'] as List<dynamic>);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI Tarif Önerisi'),
        actions: [
          IconButton(icon: const Icon(Icons.shopping_bag), onPressed: () => context.push('/market')),
          IconButton(icon: const Icon(Icons.shield_outlined), onPressed: () => context.push('/blacklist')),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _ingCtrl,
                  decoration: const InputDecoration(hintText: 'Evdeki malzemeyi ekle...'),
                ),
              ),
              IconButton(
                icon: const Icon(Icons.add_circle),
                onPressed: () {
                  final v = _ingCtrl.text.trim();
                  if (v.isNotEmpty) {
                    setState(() => _pantry.add(v));
                    _ingCtrl.clear();
                  }
                },
              ),
            ],
          ),
          Wrap(
            spacing: 6,
            children: _pantry
                .map((ing) => Chip(
                      label: Text(ing),
                      onDeleted: () => setState(() => _pantry.remove(ing)),
                    ))
                .toList(),
          ),
          const SizedBox(height: 12),
          SegmentedButton<int>(
            segments: const [
              ButtonSegment(value: 1, label: Text('Mod 1 (Evdekiler)')),
              ButtonSegment(value: 2, label: Text('Mod 2 (+1-2 Ek & Bütçe)')),
            ],
            selected: {_mode},
            onSelectionChanged: (s) => setState(() => _mode = s.first),
          ),
          if (_mode == 2) ...[
            const SizedBox(height: 8),
            TextField(
              controller: _budgetCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Maksimum Ek Bütçe (₺)'),
            ),
          ],
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: _mood,
            decoration: const InputDecoration(labelText: 'Ruh Haliniz'),
            items: const [
              DropdownMenuItem(value: 'mutlu', child: Text('😊 Mutlu')),
              DropdownMenuItem(value: 'uzgun', child: Text('😔 Üzgün')),
              DropdownMenuItem(value: 'stresli', child: Text('😫 Stresli')),
              DropdownMenuItem(value: 'yorgun', child: Text('😴 Yorgun')),
              DropdownMenuItem(value: 'enerjik', child: Text('⚡ Enerjik')),
            ],
            onChanged: (v) => setState(() => _mood = v!),
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            icon: const Icon(Icons.auto_awesome),
            label: const Text('Bana En Uygun 5 Tarifi Öner'),
            onPressed: _fetchRecommendations,
          ),
          const SizedBox(height: 16),
          ..._results.map((r) {
            final missing = r['missing_ingredients'] as List<dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('${r['image_emoji']} ${r['title']} (${r['rank_score']} Puan)',
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 4),
                    Text(r['explanation'] as String),
                    if (missing.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          'Eksik Maliyet: ~${r['estimated_missing_cost_tl']} ₺',
                          style: const TextStyle(color: Colors.deepOrange, fontWeight: FontWeight.w600),
                        ),
                      ),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.end,
                      children: [
                        TextButton(
                          onPressed: () => context.push('/recipes/${r['recipe_id']}'),
                          child: const Text('Detay'),
                        ),
                        FilledButton(
                          onPressed: () => context.push('/cooking/${r['recipe_id']}'),
                          child: const Text('Adım Adım Pişir'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          }),
        ],
      ),
    );
  }
}
