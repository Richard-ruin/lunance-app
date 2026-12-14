import '../models/user_model.dart';
import 'api_client.dart';

class AuthService {
  Future<Map<String, dynamic>> checkHealth() async {
    final res = await apiClient.get('/health', auth: false);
    return (res as Map<String, dynamic>?) ?? {};
  }

  Future<UserModel> register({
    required String username,
    required String email,
    required String password,
    required String fullName,
  }) async {
    final res = await apiClient.post(
      '/api/auth/register',
      auth: false,
      body: {
        'username': username,
        'email': email,
        'password': password,
        'full_name': fullName,
      },
    ) as Map<String, dynamic>;
    await apiClient.saveToken(res['access_token'] as String);
    return UserModel.fromJson(res['user'] as Map<String, dynamic>);
  }

  Future<UserModel> login({
    required String username,
    required String password,
  }) async {
    final res = await apiClient.post(
      '/api/auth/login',
      auth: false,
      body: {
        'username': username,
        'password': password,
      },
    ) as Map<String, dynamic>;
    await apiClient.saveToken(res['access_token'] as String);
    return UserModel.fromJson(res['user'] as Map<String, dynamic>);
  }

  Future<UserModel> getMe() async {
    final res = await apiClient.get('/api/auth/me') as Map<String, dynamic>;
    return UserModel.fromJson(res);
  }

  Future<UserModel> completeOnboarding({
    required double monthlyIncome,
    required double currentSavings,
    required String occupation,
    required BudgetAllocation allocation,
  }) async {
    final res = await apiClient.post(
      '/api/auth/onboarding',
      body: {
        'monthly_income': monthlyIncome,
        'current_savings': currentSavings,
        'occupation': occupation,
        'budget_allocation': allocation.toJson(),
      },
    ) as Map<String, dynamic>;
    return UserModel.fromJson(res);
  }

  Future<UserModel> updateProfile({
    String? fullName,
    double? monthlyIncome,
    double? currentSavings,
    String? occupation,
    BudgetAllocation? allocation,
  }) async {
    final body = <String, dynamic>{};
    if (fullName != null) body['full_name'] = fullName;
    if (monthlyIncome != null) body['monthly_income'] = monthlyIncome;
    if (currentSavings != null) body['current_savings'] = currentSavings;
    if (occupation != null) body['occupation'] = occupation;
    if (allocation != null) body['budget_allocation'] = allocation.toJson();

    final res = await apiClient.put('/api/auth/profile', body: body) as Map<String, dynamic>;
    return UserModel.fromJson(res);
  }

  Future<void> logout() async {
    await apiClient.clearToken();
  }
}

final authService = AuthService();
