import 'package:intl/intl.dart';

class Formatters {
  static final NumberFormat _idrFormat = NumberFormat.currency(
    locale: 'id_ID',
    symbol: 'Rp ',
    decimalDigits: 0,
  );

  static String rupiah(num amount) {
    return _idrFormat.format(amount.round());
  }

  static String compactRupiah(num amount) {
    final absVal = amount.abs();
    final sign = amount < 0 ? '-' : '';
    if (absVal >= 1000000000) {
      return '${sign}Rp ${(absVal / 1000000000).toStringAsFixed(1)}M';
    }
    if (absVal >= 1000000) {
      return '${sign}Rp ${(absVal / 1000000).toStringAsFixed(1)}jt';
    }
    if (absVal >= 1000) {
      return '${sign}Rp ${(absVal / 1000).toStringAsFixed(0)}rb';
    }
    return rupiah(amount);
  }

  static String shortDate(DateTime dt) {
    return DateFormat('dd MMM yyyy').format(dt.toLocal());
  }

  static String dateTime(DateTime dt) {
    return DateFormat('dd MMM, HH:mm').format(dt.toLocal());
  }

  static String timeOnly(DateTime dt) {
    return DateFormat('HH:mm').format(dt.toLocal());
  }
}
