// Onur Oybak — go_router Gezinme Yapılandırması
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/auth/auth_screen.dart';
import '../features/blacklist/blacklist_screen.dart';
import '../features/cooking_session/cooking_guide_screen.dart';
import '../features/market/market_screen.dart';
import '../features/recipes/recipe_detail_screen.dart';
import '../features/recommendations/recommendation_screen.dart';
import '../features/survey/survey_screen.dart';
import 'api_client.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  final token = ref.watch(authTokenProvider);

  return GoRouter(
    initialLocation: token == null ? '/auth' : '/recommendations',
    routes: [
      GoRoute(path: '/auth', builder: (context, state) => const AuthScreen()),
      GoRoute(path: '/survey', builder: (context, state) => const SurveyScreen()),
      GoRoute(path: '/blacklist', builder: (context, state) => const BlacklistScreen()),
      GoRoute(path: '/recommendations', builder: (context, state) => const RecommendationScreen()),
      GoRoute(path: '/market', builder: (context, state) => const MarketScreen()),
      GoRoute(
        path: '/recipes/:id',
        builder: (context, state) => RecipeDetailScreen(
          recipeId: int.parse(state.pathParameters['id']!),
        ),
      ),
      GoRoute(
        path: '/cooking/:recipeId',
        builder: (context, state) => CookingGuideScreen(
          recipeId: int.parse(state.pathParameters['recipeId']!),
        ),
      ),
    ],
  );
});
