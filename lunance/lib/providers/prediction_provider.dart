import 'package:flutter/foundation.dart';

import '../models/prediction_model.dart';
import '../services/prediction_service.dart';

class PredictionProvider extends ChangeNotifier {
  PredictionInsightsModel? _insights;
  bool _loading = false;
  String? _error;

  PredictionInsightsModel? get insights => _insights;
  bool get isLoading => _loading;
  String? get error => _error;

  Future<void> refresh() async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _insights = await predictionService.getInsights();
    } catch (e) {
      _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }
}
