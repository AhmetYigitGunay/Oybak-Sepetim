// Onur Oybak — Flutter Uygulama Giriş Noktası (Riverpod + go_router + Tema)
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/app_router.dart';
import 'core/app_theme.dart';

void main() {
  runApp(const ProviderScope(child: TarifimCepteApp()));
}

class TarifimCepteApp extends ConsumerWidget {
  const TarifimCepteApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'TarifimCepte',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      routerConfig: router,
    );
  }
}
