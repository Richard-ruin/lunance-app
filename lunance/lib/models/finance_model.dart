class TransactionModel {
  final String id;
  final String userId;
  final String type; // income | expense
  final double amount;
  final String category;
  final String allocationBucket;
  final String description;
  final DateTime date;
  final String source;

  const TransactionModel({
    required this.id,
    required this.userId,
    required this.type,
    required this.amount,
    required this.category,
    required this.allocationBucket,
    required this.description,
    required this.date,
    required this.source,
  });

  bool get isIncome => type == 'income';

  factory TransactionModel.fromJson(Map<String, dynamic> json) {
    return TransactionModel(
      id: json['id']?.toString() ?? '',
      userId: json['user_id']?.toString() ?? '',
      type: json['type']?.toString() ?? 'expense',
      amount: (json['amount'] as num?)?.toDouble() ?? 0.0,
      category: json['category']?.toString() ?? 'Lainnya',
      allocationBucket: json['allocation_bucket']?.toString() ?? 'wants',
      description: json['description']?.toString() ?? '',
      date: DateTime.tryParse(json['date']?.toString() ?? '') ?? DateTime.now(),
      source: json['source']?.toString() ?? 'manual',
    );
  }
}

class SemanticSearchItemModel {
  final TransactionModel transaction;
  final double similarityScore;

  const SemanticSearchItemModel({
    required this.transaction,
    required this.similarityScore,
  });

  factory SemanticSearchItemModel.fromJson(Map<String, dynamic> json) {
    return SemanticSearchItemModel(
      transaction: TransactionModel.fromJson(json['transaction'] as Map<String, dynamic>),
      similarityScore: (json['similarity_score'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class GoalModel {
  final String id;
  final String title;
  final double targetAmount;
  final double currentAmount;
  final double remainingAmount;
  final double progressPercentage;
  final int? deadlineMonths;
  final double? recommendedMonthlySaving;
  final String category;
  final String status;
  final String? notes;

  const GoalModel({
    required this.id,
    required this.title,
    required this.targetAmount,
    required this.currentAmount,
    required this.remainingAmount,
    required this.progressPercentage,
    this.deadlineMonths,
    this.recommendedMonthlySaving,
    required this.category,
    required this.status,
    this.notes,
  });

  factory GoalModel.fromJson(Map<String, dynamic> json) {
    return GoalModel(
      id: json['id']?.toString() ?? '',
      title: json['title']?.toString() ?? '',
      targetAmount: (json['target_amount'] as num?)?.toDouble() ?? 0.0,
      currentAmount: (json['current_amount'] as num?)?.toDouble() ?? 0.0,
      remainingAmount: (json['remaining_amount'] as num?)?.toDouble() ?? 0.0,
      progressPercentage: (json['progress_percentage'] as num?)?.toDouble() ?? 0.0,
      deadlineMonths: (json['deadline_months'] as num?)?.toInt(),
      recommendedMonthlySaving: (json['recommended_monthly_saving'] as num?)?.toDouble(),
      category: json['category']?.toString() ?? 'Target Tabungan Barang',
      status: json['status']?.toString() ?? 'active',
      notes: json['notes']?.toString(),
    );
  }
}

class BucketStatusModel {
  final String bucket;
  final double targetPercent;
  final double budgetLimit;
  final double spent;
  final double remaining;
  final double usagePercent;
  final String status; // safe | warning | over

  const BucketStatusModel({
    required this.bucket,
    required this.targetPercent,
    required this.budgetLimit,
    required this.spent,
    required this.remaining,
    required this.usagePercent,
    required this.status,
  });

  factory BucketStatusModel.fromJson(Map<String, dynamic> json) {
    return BucketStatusModel(
      bucket: json['bucket']?.toString() ?? '',
      targetPercent: (json['target_percent'] as num?)?.toDouble() ?? 0.0,
      budgetLimit: (json['budget_limit'] as num?)?.toDouble() ?? 0.0,
      spent: (json['spent'] as num?)?.toDouble() ?? 0.0,
      remaining: (json['remaining'] as num?)?.toDouble() ?? 0.0,
      usagePercent: (json['usage_percent'] as num?)?.toDouble() ?? 0.0,
      status: json['status']?.toString() ?? 'safe',
    );
  }
}

class CategoryBreakdownItem {
  final String category;
  final String bucket;
  final double total;
  final int count;
  final double percentage;

  const CategoryBreakdownItem({
    required this.category,
    required this.bucket,
    required this.total,
    required this.count,
    required this.percentage,
  });

  factory CategoryBreakdownItem.fromJson(Map<String, dynamic> json) {
    return CategoryBreakdownItem(
      category: json['category']?.toString() ?? '',
      bucket: json['bucket']?.toString() ?? 'wants',
      total: (json['total'] as num?)?.toDouble() ?? 0.0,
      count: (json['count'] as num?)?.toInt() ?? 0,
      percentage: (json['percentage'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class BudgetSummaryModel {
  final String period;
  final String periodLabel;
  final double monthlyIncomeBase;
  final double totalIncome;
  final double totalExpense;
  final double netCashflow;
  final double realSavingsBalance;
  final Map<String, BucketStatusModel> buckets;
  final List<CategoryBreakdownItem> categoryBreakdown;
  final int transactionCount;

  const BudgetSummaryModel({
    required this.period,
    required this.periodLabel,
    required this.monthlyIncomeBase,
    required this.totalIncome,
    required this.totalExpense,
    required this.netCashflow,
    required this.realSavingsBalance,
    required this.buckets,
    required this.categoryBreakdown,
    required this.transactionCount,
  });

  factory BudgetSummaryModel.fromJson(Map<String, dynamic> json) {
    final rawBuckets = json['buckets'] as Map<String, dynamic>? ?? {};
    final parsedBuckets = <String, BucketStatusModel>{};
    rawBuckets.forEach((k, v) {
      if (v is Map<String, dynamic>) {
        parsedBuckets[k] = BucketStatusModel.fromJson(v);
      }
    });

    final rawBreakdown = json['category_breakdown'] as List<dynamic>? ?? [];
    return BudgetSummaryModel(
      period: json['period']?.toString() ?? 'this_month',
      periodLabel: json['period_label']?.toString() ?? 'bulan ini',
      monthlyIncomeBase: (json['monthly_income_base'] as num?)?.toDouble() ?? 0.0,
      totalIncome: (json['total_income'] as num?)?.toDouble() ?? 0.0,
      totalExpense: (json['total_expense'] as num?)?.toDouble() ?? 0.0,
      netCashflow: (json['net_cashflow'] as num?)?.toDouble() ?? 0.0,
      realSavingsBalance: (json['real_savings_balance'] as num?)?.toDouble() ?? 0.0,
      buckets: parsedBuckets,
      categoryBreakdown: rawBreakdown
          .whereType<Map<String, dynamic>>()
          .map(CategoryBreakdownItem.fromJson)
          .toList(),
      transactionCount: (json['transaction_count'] as num?)?.toInt() ?? 0,
    );
  }
}

class HealthScoreModel {
  final int score;
  final String grade;
  final String statusLabel;
  final double savingsRatePercent;
  final double expenseToIncomePercent;
  final int budgetAdherenceScore;
  final int activeGoalsCount;
  final List<String> recommendations;

  const HealthScoreModel({
    required this.score,
    required this.grade,
    required this.statusLabel,
    required this.savingsRatePercent,
    required this.expenseToIncomePercent,
    required this.budgetAdherenceScore,
    required this.activeGoalsCount,
    required this.recommendations,
  });

  factory HealthScoreModel.fromJson(Map<String, dynamic> json) {
    return HealthScoreModel(
      score: (json['score'] as num?)?.toInt() ?? 0,
      grade: json['grade']?.toString() ?? 'C',
      statusLabel: json['status_label']?.toString() ?? '',
      savingsRatePercent: (json['savings_rate_percent'] as num?)?.toDouble() ?? 0.0,
      expenseToIncomePercent: (json['expense_to_income_percent'] as num?)?.toDouble() ?? 0.0,
      budgetAdherenceScore: (json['budget_adherence_score'] as num?)?.toInt() ?? 0,
      activeGoalsCount: (json['active_goals_count'] as num?)?.toInt() ?? 0,
      recommendations: (json['recommendations'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList(),
    );
  }
}
