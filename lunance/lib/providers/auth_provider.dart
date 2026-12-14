import 'package:flutter/foundation.dart';

import '../models/user_model.dart';
import '../services/api_client.dart';
import '../services/auth_service.dart';

class AuthProvider extends ChangeNotifier {
  UserModel? _user;
  bool _loading = false;
  bool _initialized = false;
  String? _error;
  Map<String, dynamic>? _serverHealth;

  UserModel? get user => _user;
  bool get isLoading => _loading;
  bool get isInitialized => _initialized;
  bool get isAuthenticated => _user != null;
  String? get error => _error;
  Map<String, dynamic>? get serverHealth => _serverHealth;

  Future<void> initialize() async {
    _loading = true;
    notifyListeners();
    try {
      await apiClient.loadToken();
      try {
        _serverHealth = await authService.checkHealth();
      } catch (_) {
        _serverHealth = null;
      }
      if (apiClient.token != null && apiClient.token!.isNotEmpty) {
        _user = await authService.getMe();
      }
    } catch (_) {
      await apiClient.clearToken();
      _user = null;
    } finally {
      _loading = false;
      _initialized = true;
      notifyListeners();
    }
  }

  Future<void> refreshHealth() async {
    try {
      _serverHealth = await authService.checkHealth();
    } catch (_) {
      _serverHealth = null;
    }
    notifyListeners();
  }

  Future<bool> login(String username, String password) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _user = await authService.login(username: username, password: password);
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<bool> register({
    required String username,
    required String email,
    required String password,
    required String fullName,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _user = await authService.register(
        username: username,
        email: email,
        password: password,
        fullName: fullName,
      );
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<bool> completeOnboarding({
    required double monthlyIncome,
    required double currentSavings,
    required String occupation,
    required BudgetAllocation allocation,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _user = await authService.completeOnboarding(
        monthlyIncome: monthlyIncome,
        currentSavings: currentSavings,
        occupation: occupation,
        allocation: allocation,
      );
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<bool> updateProfile({
    String? fullName,
    double? monthlyIncome,
    double? currentSavings,
    String? occupation,
    BudgetAllocation? allocation,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _user = await authService.updateProfile(
        fullName: fullName,
        monthlyIncome: monthlyIncome,
        currentSavings: currentSavings,
        occupation: occupation,
        allocation: allocation,
      );
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> logout() async {
    await authService.logout();
    _user = null;
    notifyListeners();
  }
}
