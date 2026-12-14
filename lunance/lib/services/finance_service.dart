import 'dart:typed_data';

import '../models/finance_model.dart';
import 'api_client.dart';

class FinanceService {
  Future<List<String>> getCategories() async {
    final res = await apiClient.get('/api/finance/categories', auth: false) as Map<String, dynamic>;
    return (res['categories'] as List<dynamic>? ?? []).map((e) => e.toString()).toList();
  }

  Future<List<TransactionModel>> listTransactions({
    String? type,
    String? period,
    String? search,
  }) async {
    final query = <String, String>{};
    if (type != null && type.isNotEmpty) query['type'] = type;
    if (period != null && period.isNotEmpty) query['period'] = period;
    if (search != null && search.isNotEmpty) query['search'] = search;

    final res = await apiClient.get('/api/finance/transactions', query: query) as List<dynamic>;
    return res
        .whereType<Map<String, dynamic>>()
        .map(TransactionModel.fromJson)
        .toList();
  }

  Future<TransactionModel> createTransaction({
    required String type,
    required double amount,
    required String description,
    String? category,
    String? date,
  }) async {
    final body = <String, dynamic>{
      'type': type,
      'amount': amount,
      'description': description,
      'source': 'manual',
    };
    if (category != null && category.isNotEmpty) body['category'] = category;
    if (date != null && date.isNotEmpty) body['date'] = date;

    final res = await apiClient.post('/api/finance/transactions', body: body) as Map<String, dynamic>;
    return TransactionModel.fromJson(res);
  }

  Future<void> deleteTransaction(String id) async {
    await apiClient.delete('/api/finance/transactions/$id');
  }

  Future<List<SemanticSearchItemModel>> semanticSearch(String query) async {
    final res = await apiClient.post(
      '/api/finance/transactions/semantic-search',
      body: {'query': query, 'top_k': 10, 'min_score': 0.25},
    ) as List<dynamic>;
    return res
        .whereType<Map<String, dynamic>>()
        .map(SemanticSearchItemModel.fromJson)
        .toList();
  }

  Future<List<GoalModel>> listGoals() async {
    final res = await apiClient.get('/api/finance/goals') as List<dynamic>;
    return res.whereType<Map<String, dynamic>>().map(GoalModel.fromJson).toList();
  }

  Future<GoalModel> createGoal({
    required String title,
    required double targetAmount,
    double currentAmount = 0.0,
    int? deadlineMonths,
  }) async {
    final body = <String, dynamic>{
      'title': title,
      'target_amount': targetAmount,
      'current_amount': currentAmount,
    };
    if (deadlineMonths != null) body['deadline_months'] = deadlineMonths;
    final res = await apiClient.post('/api/finance/goals', body: body) as Map<String, dynamic>;
    return GoalModel.fromJson(res);
  }

  Future<GoalModel> contributeGoal(String goalId, double amount) async {
    final res = await apiClient.post(
      '/api/finance/goals/$goalId/contribute',
      body: {'amount': amount, 'record_as_transaction': true},
    ) as Map<String, dynamic>;
    return GoalModel.fromJson(res);
  }

  Future<void> deleteGoal(String goalId) async {
    await apiClient.delete('/api/finance/goals/$goalId');
  }

  Future<BudgetSummaryModel> getSummary({String period = 'this_month'}) async {
    final res = await apiClient.get('/api/finance/summary', query: {'period': period})
        as Map<String, dynamic>;
    return BudgetSummaryModel.fromJson(res);
  }

  Future<HealthScoreModel> getHealthScore() async {
    final res = await apiClient.get('/api/finance/health') as Map<String, dynamic>;
    return HealthScoreModel.fromJson(res);
  }

  Future<Uint8List> downloadExcelReport({String period = 'this_month'}) {
    return apiClient.downloadBytes('/api/finance/export/xlsx', query: {'period': period});
  }
}

final financeService = FinanceService();
