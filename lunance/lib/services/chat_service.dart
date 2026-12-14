import 'package:web_socket_channel/web_socket_channel.dart';

import '../core/app_config.dart';
import '../models/chat_model.dart';
import 'api_client.dart';

class ChatService {
  Future<List<ChatSessionModel>> listSessions() async {
    final res = await apiClient.get('/api/chat/sessions') as List<dynamic>;
    return res
        .whereType<Map<String, dynamic>>()
        .map(ChatSessionModel.fromJson)
        .toList();
  }

  Future<ChatSessionModel> createSession({String title = 'Obrolan Baru'}) async {
    final res = await apiClient.post(
      '/api/chat/sessions',
      body: {'title': title},
    ) as Map<String, dynamic>;
    return ChatSessionModel.fromJson(res);
  }

  Future<void> deleteSession(String sessionId) async {
    await apiClient.delete('/api/chat/sessions/$sessionId');
  }

  Future<List<ChatMessageModel>> getMessages(String sessionId) async {
    final res = await apiClient.get('/api/chat/sessions/$sessionId/messages') as List<dynamic>;
    return res
        .whereType<Map<String, dynamic>>()
        .map(ChatMessageModel.fromJson)
        .toList();
  }

  Future<Map<String, dynamic>> sendMessage({
    String? sessionId,
    required String message,
    bool autoConfirm = false,
  }) async {
    final res = await apiClient.post(
      '/api/chat/send',
      body: {
        if (sessionId != null) 'session_id': sessionId,
        'message': message,
        'auto_confirm': autoConfirm,
      },
    ) as Map<String, dynamic>;
    return {
      'session_id': res['session_id']?.toString() ?? sessionId ?? '',
      'user_message': ChatMessageModel.fromJson(res['user_message'] as Map<String, dynamic>),
      'assistant_message': ChatMessageModel.fromJson(res['assistant_message'] as Map<String, dynamic>),
    };
  }

  Future<Map<String, dynamic>> confirmAction(
    String actionId, {
    Map<String, dynamic>? overrides,
  }) async {
    final res = await apiClient.post(
      '/api/chat/confirm-action',
      body: {
        'action_id': actionId,
        if (overrides != null) 'overrides': overrides,
      },
    ) as Map<String, dynamic>;
    return res;
  }

  Future<Map<String, dynamic>> cancelAction(String actionId) async {
    final res = await apiClient.post(
      '/api/chat/cancel-action',
      body: {'action_id': actionId},
    ) as Map<String, dynamic>;
    return res;
  }

  WebSocketChannel? connectWebSocket(String sessionId) {
    final token = apiClient.token;
    if (token == null || token.isEmpty) return null;
    final uri = Uri.parse('${AppConfig.wsBaseUrl}/ws/chat/$sessionId?token=$token');
    return WebSocketChannel.connect(uri);
  }
}

final chatService = ChatService();
