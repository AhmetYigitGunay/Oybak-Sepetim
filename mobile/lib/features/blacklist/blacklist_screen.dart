// Onur Oybak — Kara Liste & Alerjen Ekranı
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/api_client.dart';

class BlacklistScreen extends ConsumerStatefulWidget {
  const BlacklistScreen({super.key});

  @override
  ConsumerState<BlacklistScreen> createState() => _BlacklistScreenState();
}

class _BlacklistScreenState extends ConsumerState<BlacklistScreen> {
  List<dynamic> _items = [];
  String _selectedAllergen = 'fıstık';
  String _reason = 'alerji';

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<void> _refresh() async {
    final resp = await ref.read(dioClientProvider).get('/blacklist');
    setState(() => _items = resp.data as List<dynamic>);
  }

  Future<void> _add() async {
    await ref.read(dioClientProvider).post('/blacklist', data: {
      'allergen_tag': _selectedAllergen,
      'reason': _reason,
    });
    await _refresh();
  }

  Future<void> _remove(int id) async {
    await ref.read(dioClientProvider).delete('/blacklist/$id');
    await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Kara Liste & Alerji')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Row(
              children: [
                Expanded(
                  child: DropdownButton<String>(
                    value: _selectedAllergen,
                    isExpanded: true,
                    items: const [
                      DropdownMenuItem(value: 'fıstık', child: Text('Yer Fıstığı')),
                      DropdownMenuItem(value: 'laktoz', child: Text('Laktoz / Süt')),
                      DropdownMenuItem(value: 'gluten', child: Text('Gluten')),
                      DropdownMenuItem(value: 'yumurta', child: Text('Yumurta')),
                      DropdownMenuItem(value: 'balık', child: Text('Balık / Deniz Ürünü')),
                    ],
                    onChanged: (v) => setState(() => _selectedAllergen = v!),
                  ),
                ),
                const SizedBox(width: 12),
                FilledButton(onPressed: _add, child: const Text('Ekle')),
              ],
            ),
            const Divider(),
            Expanded(
              child: ListView.builder(
                itemCount: _items.length,
                itemBuilder: (ctx, i) {
                  final item = _items[i];
                  final label = item['ingredient_name'] ?? item['allergen_tag'] ?? 'Kayıt';
                  return ListTile(
                    leading: const Icon(Icons.warning_amber_rounded, color: Colors.red),
                    title: Text('$label (${item['reason']})'),
                    trailing: IconButton(
                      icon: const Icon(Icons.delete_outline),
                      onPressed: () => _remove(item['id'] as int),
                    ),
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
