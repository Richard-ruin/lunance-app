import '../models/prediction_model.dart';
import 'api_client.dart';

class PredictionService {
  Future<PredictionInsightsModel> getInsights() async {
    final res = await apiClient.get('/api/predictions/insights') as Map<String, dynamic>;
    return PredictionInsightsModel.fromJson(res);
  }
}

final predictionService = PredictionService();
