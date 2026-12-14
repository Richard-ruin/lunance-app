import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../models/chat_model.dart';
import '../services/chat_service.dart';

class ChatProvider extends ChangeNotifier {
  List<ChatSessionModel> _sessions = [];
  String? _currentSessionId;
  List<ChatMessageModel> _messages = [];
  bool _loading = false;
  bool _sending = false;
  bool _showNluBadges = true;
  String? _error;

  WebSocketChannel? _channel;
  StreamSubscription? _wsSub;
  bool _wsConnected = false;

  List<ChatSessionModel> get sessions => _sessions;
  String? get currentSessionId => _currentSessionId;
  List<ChatMessageModel> get messages => _messages;
  bool get isLoading => _loading;
  bool get isSending => _sending;
  bool get showNluBadges => _showNluBadges;
  bool get isWsConnected => _wsConnected;
  String? get error => _error;

  void toggleNluBadges() {
    _showNluBadges = !_showNluBadges;
    notifyListeners();
  }

  Future<void> loadSessions() async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      _sessions = await chatService.listSessions();
      if (_sessions.isEmpty) {
        final created = await chatService.createSession(title: 'Obrolan Luna');
        _sessions = [created];
      }
      await selectSession(_sessions.first.id);
    } catch (e) {
      _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> createNewSession() async {
    try {
      final created = await chatService.createSession(title: 'Obrolan Baru');
      _sessions.insert(0, created);
      await selectSession(created.id);
    } catch (e) {
      _error = e.toString();
      notifyListeners();
    }
  }

  Future<void> deleteSession(String sessionId) async {
    try {
      await chatService.deleteSession(sessionId);
      _sessions.removeWhere((s) => s.id == sessionId);
      if (_currentSessionId == sessionId) {
        if (_sessions.isEmpty) {
          await createNewSession();
        } else {
          await selectSession(_sessions.first.id);
        }
      } else {
        notifyListeners();
      }
    } catch (e) {
      _error = e.toString();
      notifyListeners();
    }
  }

  Future<void> selectSession(String sessionId) async {
    _currentSessionId = sessionId;
    _messages = [];
    notifyListeners();
    try {
      _messages = await chatService.getMessages(sessionId);
      _connectWs(sessionId);
    } catch (e) {
      _error = e.toString();
    } finally {
      notifyListeners();
    }
  }

  void _disconnectWs() {
    _wsSub?.cancel();
    _wsSub = null;
    _channel?.sink.close();
    _channel = null;
    _wsConnected = false;
  }

  void _connectWs(String sessionId) {
    _disconnectWs();
    try {
      final ch = chatService.connectWebSocket(sessionId);
      if (ch == null) return;
      _channel = ch;
      _wsSub = ch.stream.listen(
        (raw) {
          try {
            final data = jsonDecode(raw.toString()) as Map<String, dynamic>;
            final event = data['event']?.toString();
            if (event == 'connected') {
              _wsConnected = true;
              notifyListeners();
            } else if (event == 'typing') {
              _sending = data['is_typing'] == true;
              notifyListeners();
            } else if (event == 'chat_turn') {
              final payload = data['data'] as Map<String, dynamic>;
              final uMsg = ChatMessageModel.fromJson(payload['user_message'] as Map<String, dynamic>);
              final bMsg = ChatMessageModel.fromJson(payload['assistant_message'] as Map<String, dynamic>);
              // Remove temporary optimistic user message if present
              _messages.removeWhere((m) => m.id.startsWith('temp_'));
              _messages.addAll([uMsg, bMsg]);
              _sending = false;
              notifyListeners();
            }
          } catch (_) {}
        },
        onDone: () {
          _wsConnected = false;
          notifyListeners();
        },
        onError: (_) {
          _wsConnected = false;
          notifyListeners();
        },
      );
    } catch (_) {
      _wsConnected = false;
    }
  }

  Future<void> sendMessage(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _sending) return;

    if (_currentSessionId == null) {
      await createNewSession();
    }
    final sid = _currentSessionId!;

    // Optimistic local bubble
    _messages.add(
      ChatMessageModel(
        id: 'temp_${DateTime.now().millisecondsSinceEpoch}',
        sessionId: sid,
        role: 'user',
        content: trimmed,
        timestamp: DateTime.now(),
      ),
    );
    _sending = true;
    _error = null;
    notifyListeners();

    if (_wsConnected && _channel != null) {
      try {
        _channel!.sink.add(jsonEncode({'type': 'message', 'message': trimmed}));
        return;
      } catch (_) {
        _wsConnected = false;
      }
    }

    // Reliable HTTP fallback
    try {
      final res = await chatService.sendMessage(sessionId: sid, message: trimmed);
      _messages.removeWhere((m) => m.id.startsWith('temp_'));
      _messages.add(res['user_message'] as ChatMessageModel);
      _messages.add(res['assistant_message'] as ChatMessageModel);
    } catch (e) {
      _error = e.toString();
    } finally {
      _sending = false;
      notifyListeners();
    }
  }

  Future<String?> confirmPendingAction(
    String actionId, {
    Map<String, dynamic>? overrides,
  }) async {
    try {
      final res = await chatService.confirmAction(actionId, overrides: overrides);
      for (var i = 0; i < _messages.length; i++) {
        final pa = _messages[i].pendingAction;
        if (pa != null && pa.actionId == actionId) {
          final merged = Map<String, dynamic>.from(pa.payload);
          if (overrides != null) merged.addAll(overrides);
          _messages[i] = _messages[i].copyWith(
            pendingAction: pa.copyWith(status: 'confirmed', payload: merged),
          );
          break;
        }
      }
      notifyListeners();
      return res['message']?.toString() ?? 'Berhasil disimpan!';
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      return null;
    }
  }

  Future<void> cancelPendingAction(String actionId) async {
    try {
      await chatService.cancelAction(actionId);
      for (var i = 0; i < _messages.length; i++) {
        final pa = _messages[i].pendingAction;
        if (pa != null && pa.actionId == actionId) {
          _messages[i] = _messages[i].copyWith(
            pendingAction: pa.copyWith(status: 'cancelled'),
          );
          break;
        }
      }
      notifyListeners();
    } catch (e) {
      _error = e.toString();
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _disconnectWs();
    super.dispose();
  }
}
