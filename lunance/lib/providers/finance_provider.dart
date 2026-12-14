import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../models/finance_model.dart';
import '../services/finance_service.dart';

class FinanceProvider extends ChangeNotifier {
  BudgetSummaryModel? _summary;
  HealthScoreModel? _health;
  List<TransactionModel> _transactions = [];
  List<GoalModel> _goals = [];
  List<String> _categories = [];
  List<SemanticSearchItemModel> _semanticResults = [];
  String _selectedPeriod = 'this_month';
  String? _selectedType;
  bool _loading = false;
  bool _searchingSemantic = false;
  String? _error;

  BudgetSummaryModel? get summary => _summary;
  HealthScoreModel? get health => _health;
  List<TransactionModel> get transactions => _transactions;
  List<GoalModel> get goals => _goals;
  List<String> get categories => _categories;
  List<SemanticSearchItemModel> get semanticResults => _semanticResults;
  String get selectedPeriod => _selectedPeriod;
  String? get selectedType => _selectedType;
  bool get isLoading => _loading;
  bool get isSearchingSemantic => _searchingSemantic;
  String? get error => _error;

  Future<void> refreshAll({String? period}) async {
    if (period != null) _selectedPeriod = period;
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      final results = await Future.wait([
        financeService.getSummary(period: _selectedPeriod),
        financeService.getHealthScore(),
        financeService.listTransactions(period: _selectedPeriod, type: _selectedType),
        financeService.listGoals(),
        if (_categories.isEmpty) financeService.getCategories(),
      ]);
      _summary = results[0] as BudgetSummaryModel;
      _health = results[1] as HealthScoreModel;
      _transactions = results[2] as List<TransactionModel>;
      _goals = results[3] as List<GoalModel>;
      if (results.length > 4) {
        _categories = results[4] as List<String>;
      }
    } catch (e) {
      _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> setFilters({String? period, String? type}) async {
    if (period != null) _selectedPeriod = period;
    _selectedType = type;
    _semanticResults = [];
    await refreshAll();
  }

  Future<void> runSemanticSearch(String query) async {
    if (query.trim().length < 2) {
      _semanticResults = [];
      notifyListeners();
      return;
    }
    _searchingSemantic = true;
    _error = null;
    notifyListeners();
    try {
      _semanticResults = await financeService.semanticSearch(query.trim());
    } catch (e) {
      _error = e.toString();
    } finally {
      _searchingSemantic = false;
      notifyListeners();
    }
  }

  void clearSemanticSearch() {
    _semanticResults = [];
    notifyListeners();
  }

  Future<bool> addTransaction({
    required String type,
    required double amount,
    required String description,
    String? category,
  }) async {
    try {
      await financeService.createTransaction(
        type: type,
        amount: amount,
        description: description,
        category: category,
      );
      await refreshAll();
      return true;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> deleteTransaction(String id) async {
    try {
      await financeService.deleteTransaction(id);
      await refreshAll();
      return true;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> addGoal({
    required String title,
    required double targetAmount,
    int? deadlineMonths,
  }) async {
    try {
      await financeService.createGoal(
        title: title,
        targetAmount: targetAmount,
        deadlineMonths: deadlineMonths,
      );
      await refreshAll();
      return true;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> contributeGoal(String goalId, double amount) async {
    try {
      await financeService.contributeGoal(goalId, amount);
      await refreshAll();
      return true;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> deleteGoal(String goalId) async {
    try {
      await financeService.deleteGoal(goalId);
      await refreshAll();
      return true;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<String?> exportExcelAndShare() async {
    try {
      final bytes = await financeService.downloadExcelReport(period: _selectedPeriod);
      final dir = await getTemporaryDirectory();
      final filename = 'lunance_laporan_$_selectedPeriod.xlsx';
      final file = File('${dir.path}/$filename');
      await file.writeAsBytes(bytes, flush: true);
      await Share.shareXFiles(
        [XFile(file.path)],
        subject: 'Laporan Keuangan Lunance ($_selectedPeriod)',
        text: 'Laporan keuangan Lunance v2 format Excel (.xlsx)',
      );
      return file.path;
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return null;
    }
  }
}
