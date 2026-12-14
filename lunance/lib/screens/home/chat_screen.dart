import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_theme.dart';
import '../../core/formatters.dart';
import '../../models/chat_model.dart';
import '../../providers/chat_provider.dart';
import '../../providers/finance_provider.dart';
import '../../providers/prediction_provider.dart';
import 'settings_screen.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _inputCtrl = TextEditingController();
  final _scrollCtrl = ScrollController();

  static const _quickPrompts = [
    'Abis beli kopi susu 28k',
    'Saldo saya sekarang berapa?',
    'Status budget 50 30 20 bulan ini',
    'Kesehatan keuangan saya gimana?',
    'Mau nabung beli laptop 10jt dalam 10 bulan',
  ];

  @override
  void dispose() {
    _inputCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollCtrl.hasClients) {
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent + 120,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _send([String? overrideText]) async {
    final text = (overrideText ?? _inputCtrl.text).trim();
    if (text.isEmpty) return;
    if (overrideText == null) _inputCtrl.clear();
    await context.read<ChatProvider>().sendMessage(text);
    _scrollToBottom();
  }

  Future<void> _editAndConfirm(PendingActionModel action) async {
    final isGoal = action.actionType == 'create_goal';
    final amtKey = isGoal ? 'target_amount' : 'amount';
    final descKey = isGoal ? 'title' : 'description';

    final amtCtrl = TextEditingController(
      text: ((action.payload[amtKey] as num?)?.round() ?? 0).toString(),
    );
    final descCtrl = TextEditingController(
      text: action.payload[descKey]?.toString() ?? '',
    );

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(isGoal ? 'Edit Target Tabungan' : 'Edit Transaksi'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: descCtrl,
              decoration: InputDecoration(labelText: isGoal ? 'Nama Target' : 'Deskripsi'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: amtCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Nominal (Rp)'),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Batal')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Simpan')),
        ],
      ),
    );

    if (ok == true && mounted) {
      final newAmt = double.tryParse(amtCtrl.text.replaceAll(RegExp(r'[^0-9]'), ''));
      final overrides = <String, dynamic>{
        descKey: descCtrl.text.trim(),
        if (newAmt != null && newAmt > 0) amtKey: newAmt,
      };
      final msg = await context
          .read<ChatProvider>()
          .confirmPendingAction(action.actionId, overrides: overrides);
      if (mounted && msg != null) {
        context.read<FinanceProvider>().refreshAll();
        context.read<PredictionProvider>().refresh();
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
      }
    }
    amtCtrl.dispose();
    descCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final chat = context.watch<ChatProvider>();
    if (chat.messages.isNotEmpty) _scrollToBottom();

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Luna AI', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 18)),
            Row(
              children: [
                Icon(
                  Icons.circle,
                  size: 8,
                  color: chat.isWsConnected ? AppTheme.incomeGreen : AppTheme.warningAmber,
                ),
                const SizedBox(width: 6),
                Text(
                  chat.isWsConnected ? 'IndoBERT v2 • Real-time' : 'IndoBERT v2 • HTTP',
                  style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                ),
              ],
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: chat.showNluBadges ? 'Sembunyikan Badge IndoBERT' : 'Tampilkan Badge IndoBERT',
            icon: Icon(
              chat.showNluBadges ? Icons.psychology_rounded : Icons.psychology_outlined,
              color: chat.showNluBadges ? AppTheme.accentTeal : null,
            ),
            onPressed: chat.toggleNluBadges,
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
      drawer: Drawer(
        child: SafeArea(
          child: Column(
            children: [
              ListTile(
                title: const Text('Riwayat Sesi Chat', style: TextStyle(fontWeight: FontWeight.w700)),
                trailing: IconButton(
                  icon: const Icon(Icons.add_circle_outline),
                  onPressed: () async {
                    Navigator.pop(context);
                    await chat.createNewSession();
                  },
                ),
              ),
              const Divider(height: 1),
              Expanded(
                child: ListView.builder(
                  itemCount: chat.sessions.length,
                  itemBuilder: (ctx, idx) {
                    final s = chat.sessions[idx];
                    final selected = s.id == chat.currentSessionId;
                    return ListTile(
                      selected: selected,
                      leading: const Icon(Icons.chat_outlined, size: 20),
                      title: Text(s.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                      subtitle: Text(
                        s.lastMessagePreview ?? '${s.messageCount} pesan',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12),
                      ),
                      trailing: IconButton(
                        icon: const Icon(Icons.delete_outline, size: 18),
                        onPressed: () => chat.deleteSession(s.id),
                      ),
                      onTap: () {
                        Navigator.pop(context);
                        chat.selectSession(s.id);
                      },
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
      body: Column(
        children: [
          Expanded(
            child: chat.isLoading
                ? const Center(child: CircularProgressIndicator())
                : chat.messages.isEmpty
                    ? _buildEmptyState()
                    : ListView.builder(
                        controller: _scrollCtrl,
                        padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
                        itemCount: chat.messages.length + (chat.isSending ? 1 : 0),
                        itemBuilder: (ctx, i) {
                          if (i == chat.messages.length) {
                            return const Align(
                              alignment: Alignment.centerLeft,
                              child: Padding(
                                padding: EdgeInsets.symmetric(vertical: 8),
                                child: Chip(
                                  avatar: SizedBox(
                                    width: 14,
                                    height: 14,
                                    child: CircularProgressIndicator(strokeWidth: 2),
                                  ),
                                  label: Text('Luna sedang menganalisis dengan IndoBERT...'),
                                ),
                              ),
                            );
                          }
                          return _buildMessageBubble(chat.messages[i], chat.showNluBadges);
                        },
                      ),
          ),
          SizedBox(
            height: 40,
            child: ListView.separated(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              scrollDirection: Axis.horizontal,
              itemCount: _quickPrompts.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (ctx, i) => ActionChip(
                label: Text(_quickPrompts[i], style: const TextStyle(fontSize: 12)),
                onPressed: () => _send(_quickPrompts[i]),
              ),
            ),
          ),
          const SizedBox(height: 6),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 10),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _inputCtrl,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _send(),
                      decoration: const InputDecoration(
                        hintText: 'Tulis transaksi atau tanya keuanganmu...',
                        contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    style: FilledButton.styleFrom(
                      shape: const CircleBorder(),
                      padding: const EdgeInsets.all(14),
                    ),
                    onPressed: chat.isSending ? null : () => _send(),
                    child: const Icon(Icons.send_rounded, size: 20),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                color: AppTheme.accentTeal.withValues(alpha: 0.12),
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.psychology_rounded, size: 42, color: AppTheme.accentTeal),
            ),
            const SizedBox(height: 16),
            const Text(
              'Halo! Aku Luna (IndoBERT v2)',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Text(
              '100% lokal tanpa API eksternal. Ceritakan pengeluaran, pemasukan, target tabungan, atau tanyakan kondisi keuanganmu.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMessageBubble(ChatMessageModel msg, bool showNlu) {
    final isUser = msg.isUser;
    final theme = Theme.of(context);
    final bubbleColor = isUser
        ? AppTheme.primaryNavy
        : theme.cardTheme.color ?? theme.colorScheme.surfaceContainerHighest;
    final textColor = isUser ? Colors.white : theme.colorScheme.onSurface;

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: isUser ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        children: [
          Container(
            constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
            decoration: BoxDecoration(
              color: bubbleColor,
              borderRadius: BorderRadius.only(
                topLeft: const Radius.circular(16),
                topRight: const Radius.circular(16),
                bottomLeft: Radius.circular(isUser ? 16 : 4),
                bottomRight: Radius.circular(isUser ? 4 : 16),
              ),
              border: isUser ? null : Border.all(color: Colors.grey.withValues(alpha: 0.2)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(msg.content.replaceAll('**', ''), style: TextStyle(color: textColor, height: 1.4)),
                if (!isUser && showNlu && msg.nlu != null) ...[
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 6,
                    runSpacing: 4,
                    children: [
                      _nluChip(
                        '${msg.nlu!.intent} ${(msg.nlu!.intentConfidence * 100).toStringAsFixed(0)}%',
                        AppTheme.accentTeal,
                      ),
                      if (msg.nlu!.category != null)
                        _nluChip(msg.nlu!.category!, AppTheme.primaryNavy),
                      _nluChip('${msg.nlu!.latencyMs.toStringAsFixed(0)}ms', Colors.blueGrey),
                    ],
                  ),
                ],
              ],
            ),
          ),
          if (!isUser && msg.pendingAction != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: _buildPendingActionCard(msg.pendingAction!),
            ),
          Padding(
            padding: const EdgeInsets.only(top: 3, left: 4, right: 4),
            child: Text(
              Formatters.timeOnly(msg.timestamp),
              style: TextStyle(fontSize: 10, color: Colors.grey.shade500),
            ),
          ),
        ],
      ),
    );
  }

  Widget _nluChip(String label, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(
        label,
        style: TextStyle(fontSize: 10, fontWeight: FontWeight.w600, color: color),
      ),
    );
  }

  Widget _buildPendingActionCard(PendingActionModel action) {
    final isIncome = action.actionType == 'record_income';
    final isGoal = action.actionType == 'create_goal';
    final accent = isIncome
        ? AppTheme.incomeGreen
        : (isGoal ? AppTheme.accentTeal : AppTheme.expenseCoral);

    final amount = (action.payload[isGoal ? 'target_amount' : 'amount'] as num?)?.toDouble() ?? 0;
    final title = action.payload[isGoal ? 'title' : 'description']?.toString() ?? action.summary;
    final category = action.payload['category']?.toString() ?? '';

    return ConstrainedBox(
      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.85),
      child: Card(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: accent.withValues(alpha: 0.45), width: 1.2),
        ),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    isGoal
                        ? Icons.flag_rounded
                        : (isIncome ? Icons.arrow_downward_rounded : Icons.arrow_upward_rounded),
                    size: 18,
                    color: accent,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      isGoal
                          ? 'Konfirmasi Target Tabungan'
                          : (isIncome ? 'Konfirmasi Pemasukan' : 'Konfirmasi Pengeluaran'),
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: accent),
                    ),
                  ),
                  if (action.status != 'pending')
                    Chip(
                      visualDensity: VisualDensity.compact,
                      label: Text(
                        action.status == 'confirmed' ? 'Tersimpan' : 'Dibatalkan',
                        style: const TextStyle(fontSize: 11),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 8),
              Text(title, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
              const SizedBox(height: 4),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(category, style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                  Text(
                    Formatters.rupiah(amount),
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16, color: accent),
                  ),
                ],
              ),
              if (action.status == 'pending') ...[
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: accent,
                          minimumSize: const Size(0, 40),
                        ),
                        icon: const Icon(Icons.check, size: 18),
                        label: const Text('Simpan'),
                        onPressed: () async {
                          final msg = await context
                              .read<ChatProvider>()
                              .confirmPendingAction(action.actionId);
                          if (mounted && msg != null) {
                            context.read<FinanceProvider>().refreshAll();
                            context.read<PredictionProvider>().refresh();
                            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
                          }
                        },
                      ),
                    ),
                    const SizedBox(width: 8),
                    OutlinedButton(
                      style: OutlinedButton.styleFrom(minimumSize: const Size(0, 40)),
                      onPressed: () => _editAndConfirm(action),
                      child: const Text('Edit'),
                    ),
                    const SizedBox(width: 6),
                    IconButton(
                      tooltip: 'Batalkan',
                      icon: const Icon(Icons.close, color: AppTheme.expenseCoral),
                      onPressed: () =>
                          context.read<ChatProvider>().cancelPendingAction(action.actionId),
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
