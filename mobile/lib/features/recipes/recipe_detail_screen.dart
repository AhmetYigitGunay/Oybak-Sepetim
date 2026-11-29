// Yunus Emre Çatakkaya — Tarif Detay Ekranı
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api_client.dart';

class RecipeDetailScreen extends ConsumerStatefulWidget {
  final int recipeId;
  const RecipeDetailScreen({super.key, required this.recipeId});

  @override
  ConsumerState<RecipeDetailScreen> createState() => _RecipeDetailScreenState();
}

class _RecipeDetailScreenState extends ConsumerState<RecipeDetailScreen> {
  Map<String, dynamic>? _recipe;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final resp = await ref.read(dioClientProvider).get('/recipes/${widget.recipeId}');
    setState(() => _recipe = resp.data as Map<String, dynamic>);
  }

  @override
  Widget build(BuildContext context) {
    final r = _recipe;
    if (r == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final ings = r['ingredients'] as List<dynamic>;
    return Scaffold(
      appBar: AppBar(title: Text(r['title'] as String)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(r['description'] as String),
          const SizedBox(height: 12),
          Text('Hazırlık: ${r['prep_min']} dk · ${r['servings']} Kişilik · ~${r['total_estimated_cost_tl']} ₺',
              style: const TextStyle(fontWeight: FontWeight.bold)),
          const Divider(height: 24),
          const Text('Malzemeler', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
          ...ings.map((i) => ListTile(
                dense: true,
                title: Text('${i['name']} — ${i['quantity']} ${i['unit']}'),
              )),
          const SizedBox(height: 16),
          FilledButton.icon(
            icon: const Icon(Icons.play_arrow),
            label: const Text('Adım Adım Pişirme Rehberini Başlat'),
            onPressed: () => context.push('/cooking/${widget.recipeId}'),
          ),
        ],
      ),
    );
  }
}
