class ForecastPointModel {
  final String date;
  final double predictedExpense;
  final double lowerBound;
  final double upperBound;

  const ForecastPointModel({
    required this.date,
    required this.predictedExpense,
    required this.lowerBound,
    required this.upperBound,
  });

  factory ForecastPointModel.fromJson(Map<String, dynamic> json) {
    return ForecastPointModel(
      date: json['date']?.toString() ?? '',
      predictedExpense: (json['predicted_expense'] as num?)?.toDouble() ?? 0.0,
      lowerBound: (json['lower_bound'] as num?)?.toDouble() ?? 0.0,
      upperBound: (json['upper_bound'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class MonthlyProjectionModel {
  final String month;
  final double projectedExpense;
  final double projectedIncome;
  final double projectedSavings;
  final double cumulativeSavings;

  const MonthlyProjectionModel({
    required this.month,
    required this.projectedExpense,
    required this.projectedIncome,
    required this.projectedSavings,
    required this.cumulativeSavings,
  });

  factory MonthlyProjectionModel.fromJson(Map<String, dynamic> json) {
    return MonthlyProjectionModel(
      month: json['month']?.toString() ?? '',
      projectedExpense: (json['projected_expense'] as num?)?.toDouble() ?? 0.0,
      projectedIncome: (json['projected_income'] as num?)?.toDouble() ?? 0.0,
      projectedSavings: (json['projected_savings'] as num?)?.toDouble() ?? 0.0,
      cumulativeSavings: (json['cumulative_savings'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class ForecastModel {
  final String method;
  final int historyDays;
  final double avgDailyExpense;
  final double projectedNext30dExpense;
  final String trendDirection;
  final double trendChangePercent;
  final List<ForecastPointModel> dailyForecast;
  final List<MonthlyProjectionModel> monthlyProjections;
  final String summaryText;

  const ForecastModel({
    required this.method,
    required this.historyDays,
    required this.avgDailyExpense,
    required this.projectedNext30dExpense,
    required this.trendDirection,
    required this.trendChangePercent,
    required this.dailyForecast,
    required this.monthlyProjections,
    required this.summaryText,
  });

  factory ForecastModel.fromJson(Map<String, dynamic> json) {
    return ForecastModel(
      method: json['method']?.toString() ?? '',
      historyDays: (json['history_days'] as num?)?.toInt() ?? 0,
      avgDailyExpense: (json['avg_daily_expense'] as num?)?.toDouble() ?? 0.0,
      projectedNext30dExpense: (json['projected_next_30d_expense'] as num?)?.toDouble() ?? 0.0,
      trendDirection: json['trend_direction']?.toString() ?? 'stabil',
      trendChangePercent: (json['trend_change_percent'] as num?)?.toDouble() ?? 0.0,
      dailyForecast: (json['daily_forecast'] as List<dynamic>? ?? [])
          .whereType<Map<String, dynamic>>()
          .map(ForecastPointModel.fromJson)
          .toList(),
      monthlyProjections: (json['monthly_projections'] as List<dynamic>? ?? [])
          .whereType<Map<String, dynamic>>()
          .map(MonthlyProjectionModel.fromJson)
          .toList(),
      summaryText: json['summary_text']?.toString() ?? '',
    );
  }
}

class AnomalyItemModel {
  final String transactionId;
  final String date;
  final String category;
  final String description;
  final double amount;
  final double expectedUpper;
  final double deviationPercent;
  final String severity;
  final String reason;

  const AnomalyItemModel({
    required this.transactionId,
    required this.date,
    required this.category,
    required this.description,
    required this.amount,
    required this.expectedUpper,
    required this.deviationPercent,
    required this.severity,
    required this.reason,
  });

  factory AnomalyItemModel.fromJson(Map<String, dynamic> json) {
    return AnomalyItemModel(
      transactionId: json['transaction_id']?.toString() ?? '',
      date: json['date']?.toString() ?? '',
      category: json['category']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      amount: (json['amount'] as num?)?.toDouble() ?? 0.0,
      expectedUpper: (json['expected_upper'] as num?)?.toDouble() ?? 0.0,
      deviationPercent: (json['deviation_percent'] as num?)?.toDouble() ?? 0.0,
      severity: json['severity']?.toString() ?? 'medium',
      reason: json['reason']?.toString() ?? '',
    );
  }
}

class AnomalyResponseModel {
  final String method;
  final int analyzedTransactions;
  final int anomalyCount;
  final List<AnomalyItemModel> anomalies;
  final String summaryText;

  const AnomalyResponseModel({
    required this.method,
    required this.analyzedTransactions,
    required this.anomalyCount,
    required this.anomalies,
    required this.summaryText,
  });

  factory AnomalyResponseModel.fromJson(Map<String, dynamic> json) {
    return AnomalyResponseModel(
      method: json['method']?.toString() ?? '',
      analyzedTransactions: (json['analyzed_transactions'] as num?)?.toInt() ?? 0,
      anomalyCount: (json['anomaly_count'] as num?)?.toInt() ?? 0,
      anomalies: (json['anomalies'] as List<dynamic>? ?? [])
          .whereType<Map<String, dynamic>>()
          .map(AnomalyItemModel.fromJson)
          .toList(),
      summaryText: json['summary_text']?.toString() ?? '',
    );
  }
}

class PredictionInsightsModel {
  final ForecastModel forecast;
  final AnomalyResponseModel anomalies;
  final List<String> actionableTips;

  const PredictionInsightsModel({
    required this.forecast,
    required this.anomalies,
    required this.actionableTips,
  });

  factory PredictionInsightsModel.fromJson(Map<String, dynamic> json) {
    return PredictionInsightsModel(
      forecast: ForecastModel.fromJson(json['forecast'] as Map<String, dynamic>),
      anomalies: AnomalyResponseModel.fromJson(json['anomalies'] as Map<String, dynamic>),
      actionableTips: (json['actionable_tips'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList(),
    );
  }
}
