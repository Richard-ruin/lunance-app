import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_theme.dart';
import '../../core/formatters.dart';
import '../../models/finance_model.dart';
import '../../providers/finance_provider.dart';
import 'settings_screen.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  Future<void> _showAddGoalDialog(BuildContext context) async {
    final titleCtrl = TextEditingController();
    final targetCtrl = TextEditingController();
    final monthsCtrl = TextEditingController(text: '6');

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Target Tabungan Baru'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: titleCtrl, decoration: const InputDecoration(labelText: 'Nama Target')),
            const SizedBox(height: 10),
            TextField(
              controller: targetCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Target Nominal (Rp)'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: monthsCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Durasi (bulan)'),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Batal')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Buat')),
        ],
      ),
    );

    if (ok == true && context.mounted) {
      final target = double.tryParse(targetCtrl.text.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0;
      final months = int.tryParse(monthsCtrl.text);
      if (titleCtrl.text.trim().isNotEmpty && target > 0) {
        await context.read<FinanceProvider>().addGoal(
              title: titleCtrl.text.trim(),
              targetAmount: target,
              deadlineMonths: months,
            );
      }
    }
    titleCtrl.dispose();
    targetCtrl.dispose();
    monthsCtrl.dispose();
  }

  Future<void> _showContributeDialog(BuildContext context, GoalModel goal) async {
    final amtCtrl = TextEditingController(text: '100000');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Setor ke ${goal.title}'),
        content: TextField(
          controller: amtCtrl,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Nominal Setoran (Rp)'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Batal')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Setor')),
        ],
      ),
    );
    if (ok == true && context.mounted) {
      final amt = double.tryParse(amtCtrl.text.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0;
      if (amt > 0) {
        await context.read<FinanceProvider>().contributeGoal(goal.id, amt);
      }
    }
    amtCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final finance = context.watch<FinanceProvider>();
    final summary = finance.summary;
    final health = finance.health;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Ringkasan Keuangan', style: TextStyle(fontWeight: FontWeight.w700)),
        actions: [
          IconButton(
            tooltip: 'Export Laporan Excel (.xlsx)',
            icon: const Icon(Icons.file_download_outlined),
            onPressed: () async {
              final path = await finance.exportExcelAndShare();
              if (context.mounted && path == null) {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(content: Text(finance.error ?? 'Gagal export Excel')),
                );
              }
            },
          ),
          IconButton(
            tooltip: 'Pengaturan',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const SettingsScreen()),
              );
            },
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => finance.refreshAll(),
        child: finance.isLoading && summary == null
            ? const Center(child: CircularProgressIndicator())
            : ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (summary != null) _buildBalanceCard(summary),
                  const SizedBox(height: 14),
                  if (health != null) _buildHealthCard(health),
                  const SizedBox(height: 14),
                  if (summary != null) _buildBudget503020Card(summary),
                  const SizedBox(height: 14),
                  if (summary != null && summary.categoryBreakdown.isNotEmpty)
                    _buildCategoryPieCard(summary),
                  const SizedBox(height: 14),
                  _buildGoalsSection(context, finance.goals),
                ],
              ),
      ),
    );
  }

  Widget _buildBalanceCard(BudgetSummaryModel summary) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [AppTheme.primaryNavy, AppTheme.accentTeal],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Saldo Tabungan Real', style: TextStyle(color: Colors.white70, fontSize: 13)),
          const SizedBox(height: 4),
          Text(
            Formatters.rupiah(summary.realSavingsBalance),
            style: const TextStyle(color: Colors.white, fontSize: 28, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Pemasukan Bulan Ini', style: TextStyle(color: Colors.white70, fontSize: 11)),
                    const SizedBox(height: 2),
                    Text(
                      Formatters.compactRupiah(summary.totalIncome),
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: 15),
                    ),
                  ],
                ),
              ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Pengeluaran Bulan Ini', style: TextStyle(color: Colors.white70, fontSize: 11)),
                    const SizedBox(height: 2),
                    Text(
                      Formatters.compactRupiah(summary.totalExpense),
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: 15),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildHealthCard(HealthScoreModel health) {
    final color = health.score >= 80
        ? AppTheme.incomeGreen
        : (health.score >= 60 ? AppTheme.warningAmber : AppTheme.expenseCoral);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 26,
                  backgroundColor: color.withValues(alpha: 0.14),
                  child: Text(
                    health.grade,
                    style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: color),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Skor Kesehatan: ${health.score}/100',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                      ),
                      Text(
                        '${health.statusLabel} • Rasio Tabungan ${health.savingsRatePercent}%',
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (health.recommendations.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                health.recommendations.first,
                style: const TextStyle(fontSize: 13, height: 1.4),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildBudget503020Card(BudgetSummaryModel summary) {
    final needs = summary.buckets['needs'];
    final wants = summary.buckets['wants'];
    final savings = summary.buckets['savings'];

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Alokasi Budget 50 / 30 / 20', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 12),
            if (needs != null) _bucketRow('Kebutuhan (Needs)', needs, AppTheme.primaryNavy),
            const SizedBox(height: 10),
            if (wants != null) _bucketRow('Keinginan (Wants)', wants, AppTheme.warningAmber),
            const SizedBox(height: 10),
            if (savings != null) _bucketRow('Tabungan (Savings)', savings, AppTheme.incomeGreen),
          ],
        ),
      ),
    );
  }

  Widget _bucketRow(String label, BucketStatusModel b, Color color) {
    final barColor = b.status == 'over' ? AppTheme.expenseCoral : color;
    final ratio = (b.usagePercent / 100.0).clamp(0.0, 1.0);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('$label (${b.targetPercent.round()}%)', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
            Text(
              '${Formatters.compactRupiah(b.spent)} / ${Formatters.compactRupiah(b.budgetLimit)}',
              style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
            ),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(8),
          child: LinearProgressIndicator(
            value: ratio,
            minHeight: 8,
            color: barColor,
            backgroundColor: barColor.withValues(alpha: 0.15),
          ),
        ),
      ],
    );
  }

  Widget _buildCategoryPieCard(BudgetSummaryModel summary) {
    const palette = [
      AppTheme.primaryNavy,
      AppTheme.accentTeal,
      AppTheme.warningAmber,
      AppTheme.expenseCoral,
      Colors.indigo,
      Colors.purple,
    ];
    final items = summary.categoryBreakdown.take(6).toList();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Distribusi Pengeluaran', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 14),
            SizedBox(
              height: 180,
              child: PieChart(
                PieChartData(
                  sectionsSpace: 2,
                  centerSpaceRadius: 38,
                  sections: [
                    for (var i = 0; i < items.length; i++)
                      PieChartSectionData(
                        value: items[i].total,
                        color: palette[i % palette.length],
                        radius: 46,
                        title: '${items[i].percentage.round()}%',
                        titleStyle: const TextStyle(
                          color: Colors.white,
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            ...List.generate(items.length, (i) {
              final item = items[i];
              return Padding(
                padding: const EdgeInsets.symmetric(vertical: 3),
                child: Row(
                  children: [
                    Container(
                      width: 10,
                      height: 10,
                      decoration: BoxDecoration(
                        color: palette[i % palette.length],
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(child: Text(item.category, style: const TextStyle(fontSize: 13))),
                    Text(Formatters.rupiah(item.total), style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }

  Widget _buildGoalsSection(BuildContext context, List<GoalModel> goals) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Target Tabungan', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                TextButton.icon(
                  onPressed: () => _showAddGoalDialog(context),
                  icon: const Icon(Icons.add, size: 18),
                  label: const Text('Target Baru'),
                ),
              ],
            ),
            if (goals.isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Text(
                  'Belum ada target tabungan. Buat di sini atau lewat chat Luna!',
                  style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
                ),
              )
            else
              ...goals.map(
                (g) => Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(g.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                          ),
                          TextButton(
                            onPressed: () => _showContributeDialog(context, g),
                            child: const Text('+ Setor'),
                          ),
                        ],
                      ),
                      ClipRRect(
                        borderRadius: BorderRadius.circular(8),
                        child: LinearProgressIndicator(
                          value: (g.progressPercentage / 100.0).clamp(0.0, 1.0),
                          minHeight: 8,
                          color: AppTheme.accentTeal,
                          backgroundColor: AppTheme.accentTeal.withValues(alpha: 0.15),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        '${Formatters.rupiah(g.currentAmount)} / ${Formatters.rupiah(g.targetAmount)} (${g.progressPercentage}%)',
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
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
}
