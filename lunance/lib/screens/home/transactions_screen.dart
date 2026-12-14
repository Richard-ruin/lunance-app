import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_theme.dart';
import '../../core/formatters.dart';
import '../../models/finance_model.dart';
import '../../providers/finance_provider.dart';

class TransactionsScreen extends StatefulWidget {
  const TransactionsScreen({super.key});

  @override
  State<TransactionsScreen> createState() => _TransactionsScreenState();
}

class _TransactionsScreenState extends State<TransactionsScreen> {
  final _searchCtrl = TextEditingController();
  bool _semanticMode = false;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  Future<void> _showAddTransactionDialog() async {
    final descCtrl = TextEditingController();
    final amtCtrl = TextEditingController();
    String type = 'expense';
    String? category;
    final cats = context.read<FinanceProvider>().categories;

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setModalState) => AlertDialog(
          title: const Text('Catat Transaksi Manual'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'expense', label: Text('Pengeluaran')),
                    ButtonSegment(value: 'income', label: Text('Pemasukan')),
                  ],
                  selected: {type},
                  onSelectionChanged: (s) => setModalState(() => type = s.first),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: descCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Deskripsi',
                    hintText: 'Contoh: Beli es kopi susu',
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: amtCtrl,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Nominal (Rp)'),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String?>(
                  initialValue: category,
                  decoration: const InputDecoration(
                    labelText: 'Kategori (kosongkan = Auto IndoBERT)',
                  ),
                  items: [
                    const DropdownMenuItem<String?>(
                      value: null,
                      child: Text('Otomatis via IndoBERT v2'),
                    ),
                    ...cats.map((c) => DropdownMenuItem<String?>(value: c, child: Text(c))),
                  ],
                  onChanged: (v) => setModalState(() => category = v),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Batal')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Simpan')),
          ],
        ),
      ),
    );

    if (ok == true && mounted) {
      final amt = double.tryParse(amtCtrl.text.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0;
      if (descCtrl.text.trim().isNotEmpty && amt > 0) {
        await context.read<FinanceProvider>().addTransaction(
              type: type,
              amount: amt,
              description: descCtrl.text.trim(),
              category: category,
            );
      }
    }
    descCtrl.dispose();
    amtCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final finance = context.watch<FinanceProvider>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Riwayat Transaksi', style: TextStyle(fontWeight: FontWeight.w700)),
        actions: [
          IconButton(
            tooltip: _semanticMode ? 'Tutup Pencarian Semantik' : 'Cari Semantik IndoBERT',
            icon: Icon(
              Icons.manage_search_rounded,
              color: _semanticMode ? AppTheme.accentTeal : null,
            ),
            onPressed: () {
              setState(() => _semanticMode = !_semanticMode);
              if (!_semanticMode) {
                _searchCtrl.clear();
                finance.clearSemanticSearch();
              }
            },
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _showAddTransactionDialog,
        icon: const Icon(Icons.add),
        label: const Text('Catat'),
      ),
      body: Column(
        children: [
          if (_semanticMode)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
              child: TextField(
                controller: _searchCtrl,
                textInputAction: TextInputAction.search,
                onSubmitted: (v) => finance.runSemanticSearch(v),
                decoration: InputDecoration(
                  hintText: 'Cari berdasarkan makna (IndoBERT), misal: minum kopi',
                  prefixIcon: const Icon(Icons.psychology_rounded, color: AppTheme.accentTeal),
                  suffixIcon: IconButton(
                    icon: const Icon(Icons.search),
                    onPressed: () => finance.runSemanticSearch(_searchCtrl.text),
                  ),
                ),
              ),
            )
          else
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
              child: Row(
                children: [
                  _periodChip(finance, 'this_month', 'Bulan Ini'),
                  const SizedBox(width: 8),
                  _periodChip(finance, 'this_week', 'Minggu Ini'),
                  const SizedBox(width: 8),
                  _periodChip(finance, 'today', 'Hari Ini'),
                  const SizedBox(width: 8),
                  _periodChip(finance, 'last_month', 'Bulan Lalu'),
                ],
              ),
            ),
          Expanded(
            child: _semanticMode
                ? _buildSemanticList(finance)
                : RefreshIndicator(
                    onRefresh: () => finance.refreshAll(),
                    child: finance.transactions.isEmpty
                        ? const Center(child: Text('Belum ada transaksi pada periode ini.'))
                        : ListView.separated(
                            padding: const EdgeInsets.fromLTRB(16, 8, 16, 84),
                            itemCount: finance.transactions.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 8),
                            itemBuilder: (ctx, i) => _buildTxTile(finance, finance.transactions[i]),
                          ),
                  ),
          ),
        ],
      ),
    );
  }

  Widget _periodChip(FinanceProvider finance, String key, String label) {
    final selected = finance.selectedPeriod == key;
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) => finance.setFilters(period: key, type: finance.selectedType),
    );
  }

  Widget _buildSemanticList(FinanceProvider finance) {
    if (finance.isSearchingSemantic) {
      return const Center(child: CircularProgressIndicator());
    }
    if (finance.semanticResults.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'Ketik kata kunci makna lalu tekan cari untuk menggunakan IndoBERT Semantic Search.',
            textAlign: TextAlign.center,
          ),
        ),
      );
    }
    return ListView.separated(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 84),
      itemCount: finance.semanticResults.length,
      separatorBuilder: (_, __) => const SizedBox(height: 8),
      itemBuilder: (ctx, i) {
        final item = finance.semanticResults[i];
        return _buildTxTile(finance, item.transaction, similarityScore: item.similarityScore);
      },
    );
  }

  Widget _buildTxTile(FinanceProvider finance, TransactionModel tx, {double? similarityScore}) {
    final color = tx.isIncome ? AppTheme.incomeGreen : AppTheme.expenseCoral;
    return Dismissible(
      key: ValueKey(tx.id),
      direction: DismissDirection.endToStart,
      background: Container(
        alignment: Alignment.centerRight,
        padding: const EdgeInsets.only(right: 20),
        decoration: BoxDecoration(
          color: AppTheme.expenseCoral,
          borderRadius: BorderRadius.circular(14),
        ),
        child: const Icon(Icons.delete_outline, color: Colors.white),
      ),
      onDismissed: (_) => finance.deleteTransaction(tx.id),
      child: Card(
        child: ListTile(
          leading: CircleAvatar(
            backgroundColor: color.withValues(alpha: 0.12),
            child: Icon(
              tx.isIncome ? Icons.arrow_downward_rounded : Icons.arrow_upward_rounded,
              color: color,
              size: 20,
            ),
          ),
          title: Text(tx.description, style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Text(
            '${tx.category} • ${Formatters.shortDate(tx.date)}'
            '${similarityScore != null ? ' • Kemiripan ${(similarityScore * 100).toStringAsFixed(0)}%' : ''}',
            style: const TextStyle(fontSize: 12),
          ),
          trailing: Text(
            '${tx.isIncome ? '+' : '-'}${Formatters.rupiah(tx.amount)}',
            style: TextStyle(fontWeight: FontWeight.w700, color: color),
          ),
        ),
      ),
    );
  }
}
