import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_theme.dart';
import '../../core/formatters.dart';
import '../../models/prediction_model.dart';
import '../../providers/prediction_provider.dart';

class PredictionsScreen extends StatelessWidget {
  const PredictionsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final pred = context.watch<PredictionProvider>();
    final insights = pred.insights;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Prediksi & Anomali ML', style: TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: RefreshIndicator(
        onRefresh: () => pred.refresh(),
        child: pred.isLoading && insights == null
            ? const Center(child: CircularProgressIndicator())
            : insights == null
                ? const Center(child: Text('Belum ada data prediksi. Tarik untuk muat ulang.'))
                : ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      _buildForecastCard(insights.forecast),
                      const SizedBox(height: 14),
                      if (insights.forecast.monthlyProjections.isNotEmpty)
                        _buildSavingsProjectionCard(insights.forecast.monthlyProjections),
                      const SizedBox(height: 14),
                      _buildAnomalyCard(insights.anomalies),
                      const SizedBox(height: 14),
                      _buildTipsCard(insights.actionableTips),
                    ],
                  ),
      ),
    );
  }

  Widget _buildForecastCard(ForecastModel fc) {
    final trendColor = fc.trendDirection == 'naik'
        ? AppTheme.expenseCoral
        : (fc.trendDirection == 'turun' ? AppTheme.incomeGreen : AppTheme.accentTeal);

    final spots = <FlSpot>[];
    for (var i = 0; i < fc.dailyForecast.length; i++) {
      spots.add(FlSpot(i.toDouble(), fc.dailyForecast[i].predictedExpense));
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Forecast 30 Hari', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                Chip(
                  visualDensity: VisualDensity.compact,
                  label: Text(
                    'Tren ${fc.trendDirection} (${fc.trendChangePercent}%)',
                    style: TextStyle(fontSize: 11, color: trendColor, fontWeight: FontWeight.w600),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              Formatters.rupiah(fc.projectedNext30dExpense),
              style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w700),
            ),
            Text(
              'Rata-rata harian: ${Formatters.rupiah(fc.avgDailyExpense)} • ${fc.method.replaceAll('_', ' ')}',
              style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
            ),
            const SizedBox(height: 16),
            if (spots.isNotEmpty)
              SizedBox(
                height: 170,
                child: LineChart(
                  LineChartData(
                    gridData: const FlGridData(show: true, drawVerticalLine: false),
                    titlesData: const FlTitlesData(
                      topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
                      rightTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
                      bottomTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
                    ),
                    borderData: FlBorderData(show: false),
                    lineBarsData: [
                      LineChartBarData(
                        spots: spots,
                        isCurved: true,
                        color: AppTheme.accentTeal,
                        barWidth: 3,
                        dotData: const FlDotData(show: false),
                        belowBarData: BarAreaData(
                          show: true,
                          color: AppTheme.accentTeal.withValues(alpha: 0.14),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            const SizedBox(height: 10),
            Text(fc.summaryText, style: const TextStyle(fontSize: 13, height: 1.4)),
          ],
        ),
      ),
    );
  }

  Widget _buildSavingsProjectionCard(List<MonthlyProjectionModel> projections) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Proyeksi Tabungan 6 Bulan', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 14),
            SizedBox(
              height: 170,
              child: BarChart(
                BarChartData(
                  gridData: const FlGridData(show: true, drawVerticalLine: false),
                  borderData: FlBorderData(show: false),
                  titlesData: FlTitlesData(
                    topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                    rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                    bottomTitles: AxisTitles(
                      sideTitles: SideTitles(
                        showTitles: true,
                        getTitlesWidget: (v, _) {
                          final idx = v.toInt();
                          if (idx < 0 || idx >= projections.length) return const SizedBox();
                          return Text(
                            projections[idx].month.substring(5),
                            style: const TextStyle(fontSize: 11),
                          );
                        },
                      ),
                    ),
                  ),
                  barGroups: [
                    for (var i = 0; i < projections.length; i++)
                      BarChartGroupData(
                        x: i,
                        barRods: [
                          BarChartRodData(
                            toY: projections[i].cumulativeSavings.clamp(0, double.infinity),
                            color: AppTheme.primaryNavy,
                            width: 18,
                            borderRadius: const BorderRadius.vertical(top: Radius.circular(6)),
                          ),
                        ],
                      ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAnomalyCard(AnomalyResponseModel anom) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  anom.anomalyCount > 0 ? Icons.warning_amber_rounded : Icons.verified_rounded,
                  color: anom.anomalyCount > 0 ? AppTheme.warningAmber : AppTheme.incomeGreen,
                ),
                const SizedBox(width: 8),
                Text(
                  'Deteksi Anomali (${anom.anomalyCount})',
                  style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(anom.summaryText, style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
            if (anom.anomalies.isNotEmpty) ...[
              const SizedBox(height: 10),
              ...anom.anomalies.take(4).map(
                    (a) => ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.error_outline,
                        color: a.severity == 'high' ? AppTheme.expenseCoral : AppTheme.warningAmber,
                      ),
                      title: Text(a.description, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                      subtitle: Text('${a.category} • ${a.date}\n${a.reason}', style: const TextStyle(fontSize: 12)),
                      trailing: Text(
                        Formatters.compactRupiah(a.amount),
                        style: const TextStyle(fontWeight: FontWeight.w700, color: AppTheme.expenseCoral),
                      ),
                    ),
                  ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildTipsCard(List<String> tips) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Insight & Rekomendasi', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 8),
            ...tips.map(
              (t) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.lightbulb_outline, size: 18, color: AppTheme.accentTeal),
                    const SizedBox(width: 8),
                    Expanded(child: Text(t, style: const TextStyle(fontSize: 13, height: 1.4))),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
