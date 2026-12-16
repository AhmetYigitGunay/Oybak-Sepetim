// Onur Oybak — 2026 Sıcak Minimalist Mutfak Teması (Anatolian Paprika + Herb Sage + Warm Oat)
import 'package:flutter/material.dart';

class AppTheme {
  static const Color primarySpice = Color(0xFFC84B24);
  static const Color herbSage = Color(0xFF2D6A4F);
  static const Color warmOat = Color(0xFFFBF9F5);
  static const Color espressoInk = Color(0xFF1C1917);

  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(
        seedColor: primarySpice,
        secondary: herbSage,
        surface: warmOat,
        brightness: Brightness.light,
      ),
      scaffoldBackgroundColor: warmOat,
      appBarTheme: const AppBarTheme(
        backgroundColor: warmOat,
        foregroundColor: espressoInk,
        centerTitle: false,
        elevation: 0,
        scrolledUnderElevation: 1,
      ),
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: Color(0x141C1917)),
        ),
      ),
    );
  }
}
