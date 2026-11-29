// Onur Oybak — Kayıt / Giriş Ekranı (JWT Oturumu)
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api_client.dart';

class AuthScreen extends ConsumerStatefulWidget {
  const AuthScreen({super.key});

  @override
  ConsumerState<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends ConsumerState<AuthScreen> {
  final _emailCtrl = TextEditingController(text: 'demo@tarifimcepte.com');
  final _passCtrl = TextEditingController(text: 'Demo1234!');
  final _nameCtrl = TextEditingController();
  bool _isRegister = false;
  bool _loading = false;

  Future<void> _submit() async {
    setState(() => _loading = true);
    try {
      final dio = ref.read(dioClientProvider);
      final path = _isRegister ? '/auth/register' : '/auth/login';
      final body = _isRegister
          ? {
              'email': _emailCtrl.text.trim(),
              'password': _passCtrl.text,
              'full_name': _nameCtrl.text.trim(),
            }
          : {
              'email': _emailCtrl.text.trim(),
              'password': _passCtrl.text,
            };
      final resp = await dio.post(path, data: body);
      ref.read(authTokenProvider.notifier).state = resp.data['access_token'] as String;
      if (mounted) {
        context.go(_isRegister ? '/survey' : '/recommendations');
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('TarifimCepte — Giriş')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (_isRegister)
              TextField(
                controller: _nameCtrl,
                decoration: const InputDecoration(labelText: 'Ad Soyad'),
              ),
            TextField(
              controller: _emailCtrl,
              decoration: const InputDecoration(labelText: 'E-posta'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _passCtrl,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'Parola'),
            ),
            const SizedBox(height: 20),
            FilledButton(
              onPressed: _loading ? null : _submit,
              child: Text(_isRegister ? 'Kayıt Ol' : 'Giriş Yap'),
            ),
            TextButton(
              onPressed: () => setState(() => _isRegister = !_isRegister),
              child: Text(_isRegister ? 'Hesabın var mı? Giriş Yap' : 'Yeni Hesap Oluştur'),
            ),
          ],
        ),
      ),
    );
  }
}
