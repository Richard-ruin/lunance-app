import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/app_config.dart';
import '../../core/app_theme.dart';
import '../../core/formatters.dart';
import '../../providers/auth_provider.dart';
import '../../providers/theme_provider.dart';
import '../auth/login_screen.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final theme = context.watch<ThemeProvider>();
    final user = auth.user;
    final health = auth.serverHealth;

    return Scaffold(
      appBar: AppBar(title: const Text('Profil & Pengaturan')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (user != null)
            Card(
              child: ListTile(
                leading: CircleAvatar(
                  backgroundColor: AppTheme.primaryNavy,
                  foregroundColor: Colors.white,
                  child: Text(user.fullName.isNotEmpty ? user.fullName[0].toUpperCase() : 'L'),
                ),
                title: Text(user.fullName, style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text('${user.occupation} • @${user.username}\nPemasukan/bln: ${Formatters.rupiah(user.monthlyIncome)}'),
                isThreeLine: true,
              ),
            ),
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  secondary: const Icon(Icons.dark_mode_outlined),
                  title: const Text('Mode Gelap'),
                  value: theme.isDark,
                  onChanged: (_) => theme.toggle(),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.psychology_rounded, color: AppTheme.accentTeal),
                  title: const Text('Status Engine IndoBERT Lokal'),
                  subtitle: Text(
                    health != null
                        ? 'Model: ${health['indobert_base_model']}\nDevice: ${health['indobert_device']} • Tanpa API Eksternal'
                        : 'Tidak terhubung ke ${AppConfig.baseUrl}',
                  ),
                  isThreeLine: true,
                  trailing: IconButton(
                    icon: const Icon(Icons.refresh),
                    onPressed: () => auth.refreshHealth(),
                  ),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.dns_outlined),
                  title: const Text('Alamat Server Backend'),
                  subtitle: Text(AppConfig.baseUrl),
                  onTap: () async {
                    final ctrl = TextEditingController(text: AppConfig.baseUrl);
                    final ok = await showDialog<bool>(
                      context: context,
                      builder: (ctx) => AlertDialog(
                        title: const Text('Ubah URL Server'),
                        content: TextField(controller: ctrl),
                        actions: [
                          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Batal')),
                          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Simpan')),
                        ],
                      ),
                    );
                    if (ok == true) {
                      await AppConfig.setBaseUrl(ctrl.text);
                      await auth.refreshHealth();
                    }
                    ctrl.dispose();
                  },
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              foregroundColor: AppTheme.expenseCoral,
              side: const BorderSide(color: AppTheme.expenseCoral),
              minimumSize: const Size(double.infinity, 48),
            ),
            icon: const Icon(Icons.logout),
            label: const Text('Keluar Akun'),
            onPressed: () async {
              await auth.logout();
              if (context.mounted) {
                Navigator.of(context).pushAndRemoveUntil(
                  MaterialPageRoute(builder: (_) => const LoginScreen()),
                  (_) => false,
                );
              }
            },
          ),
        ],
      ),
    );
  }
}
