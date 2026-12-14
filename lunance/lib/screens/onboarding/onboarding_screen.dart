import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_theme.dart';
import '../../models/user_model.dart';
import '../../providers/auth_provider.dart';
import '../home/main_shell.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final _formKey = GlobalKey<FormState>();
  final _incomeCtrl = TextEditingController(text: '3000000');
  final _savingsCtrl = TextEditingController(text: '1000000');
  String _occupation = 'Mahasiswa';
  double _needs = 50;
  double _wants = 30;

  double get _savings => (100 - _needs - _wants).clamp(0, 100);

  @override
  void dispose() {
    _incomeCtrl.dispose();
    _savingsCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final income = double.tryParse(_incomeCtrl.text.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0;
    final savings = double.tryParse(_savingsCtrl.text.replaceAll(RegExp(r'[^0-9]'), '')) ?? 0;

    final auth = context.read<AuthProvider>();
    final ok = await auth.completeOnboarding(
      monthlyIncome: income,
      currentSavings: savings,
      occupation: _occupation,
      allocation: BudgetAllocation(needs: _needs, wants: _wants, savings: _savings),
    );
    if (!mounted) return;
    if (ok) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const MainShell()),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(auth.error ?? 'Gagal menyimpan pengaturan')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    return Scaffold(
      appBar: AppBar(title: const Text('Setup Keuangan Awal')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Atur profil keuanganmu',
                  style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 6),
                Text(
                  'Data ini dipakai Luna untuk menghitung budget 50/30/20, skor kesehatan finansial, dan proyeksi tabunganmu.',
                  style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
                ),
                const SizedBox(height: 20),
                DropdownButtonFormField<String>(
                  initialValue: _occupation,
                  decoration: const InputDecoration(labelText: 'Status / Pekerjaan'),
                  items: const [
                    DropdownMenuItem(value: 'Mahasiswa', child: Text('Mahasiswa')),
                    DropdownMenuItem(value: 'Karyawan', child: Text('Karyawan')),
                    DropdownMenuItem(value: 'Freelancer', child: Text('Freelancer')),
                    DropdownMenuItem(value: 'Wirausaha', child: Text('Wirausaha')),
                  ],
                  onChanged: (v) => setState(() => _occupation = v ?? 'Mahasiswa'),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _incomeCtrl,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Pemasukan / Uang Saku Bulanan (Rp)',
                    prefixIcon: Icon(Icons.payments_outlined),
                  ),
                  validator: (v) => (v == null || v.isEmpty) ? 'Wajib diisi' : null,
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _savingsCtrl,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Saldo Tabungan Awal (Rp)',
                    prefixIcon: Icon(Icons.savings_outlined),
                  ),
                ),
                const SizedBox(height: 22),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Alokasi Budget (50 / 30 / 20)',
                          style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
                        ),
                        const SizedBox(height: 10),
                        Text('Kebutuhan Pokok (Needs): ${_needs.round()}%'),
                        Slider(
                          value: _needs,
                          min: 20,
                          max: 70,
                          divisions: 10,
                          activeColor: AppTheme.primaryNavy,
                          onChanged: (v) {
                            setState(() {
                              _needs = v;
                              if (_needs + _wants > 95) _wants = 95 - _needs;
                            });
                          },
                        ),
                        Text('Keinginan (Wants): ${_wants.round()}%'),
                        Slider(
                          value: _wants,
                          min: 10,
                          max: 60,
                          divisions: 10,
                          activeColor: AppTheme.warningAmber,
                          onChanged: (v) {
                            setState(() {
                              _wants = v;
                              if (_needs + _wants > 95) _needs = 95 - _wants;
                            });
                          },
                        ),
                        Text(
                          'Tabungan & Investasi (Savings): ${_savings.round()}%',
                          style: const TextStyle(
                            fontWeight: FontWeight.w600,
                            color: AppTheme.incomeGreen,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 24),
                FilledButton(
                  onPressed: auth.isLoading ? null : _submit,
                  child: auth.isLoading
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                        )
                      : const Text('Mulai Pakai Lunance', style: TextStyle(fontWeight: FontWeight.w600)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
