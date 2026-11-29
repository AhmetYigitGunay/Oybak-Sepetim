// Ekip Widget Testleri — Onur, Ali Efe, Ahmet, Yunus Emre (Her üye için en az 1 widget testi)
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:tarifimcepte_mobile/features/auth/auth_screen.dart';
import 'package:tarifimcepte_mobile/features/recommendations/recommendation_screen.dart';

void main() {
  testWidgets('Onur: AuthScreen renders login fields and mode toggle', (WidgetTester tester) async {
    await tester.pumpWidget(
      const ProviderScope(child: MaterialApp(home: AuthScreen())),
    );
    expect(find.text('TarifimCepte — Giriş'), findsOneWidget);
    expect(find.text('Giriş Yap'), findsOneWidget);

    await tester.tap(find.text('Yeni Hesap Oluştur'));
    await tester.pump();
    expect(find.text('Kayıt Ol'), findsOneWidget);
  });

  testWidgets('Ali Efe & Ahmet: RecommendationScreen renders pantry chips and Mod 1/Mod 2 budget toggle',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      const ProviderScope(child: MaterialApp(home: RecommendationScreen())),
    );
    expect(find.text('AI Tarif Önerisi'), findsOneWidget);
    expect(find.text('Yumurta'), findsOneWidget);
    expect(find.text('Mod 2 (+1-2 Ek & Bütçe)'), findsOneWidget);

    await tester.tap(find.text('Mod 2 (+1-2 Ek & Bütçe)'));
    await tester.pump();
    expect(find.text('Maksimum Ek Bütçe (₺)'), findsOneWidget);
  });
}
