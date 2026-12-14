class NLUInfoModel {
  final String intent;
  final double intentConfidence;
  final String? category;
  final double? categoryConfidence;
  final String? allocationBucket;
  final Map<String, dynamic> entities;
  final double latencyMs;
  final String model;

  const NLUInfoModel({
    required this.intent,
    required this.intentConfidence,
    this.category,
    this.categoryConfidence,
    this.allocationBucket,
    required this.entities,
    required this.latencyMs,
    required this.model,
  });

  factory NLUInfoModel.fromJson(Map<String, dynamic> json) {
    return NLUInfoModel(
      intent: json['intent']?.toString() ?? 'chitchat',
      intentConfidence: (json['intent_confidence'] as num?)?.toDouble() ?? 0.0,
      category: json['category']?.toString(),
      categoryConfidence: (json['category_confidence'] as num?)?.toDouble(),
      allocationBucket: json['allocation_bucket']?.toString(),
      entities: (json['entities'] as Map<String, dynamic>?) ?? {},
      latencyMs: (json['latency_ms'] as num?)?.toDouble() ?? 0.0,
      model: json['model']?.toString() ?? 'indobert-base-p1 v2',
    );
  }
}

class PendingActionModel {
  final String actionId;
  final String actionType; // record_income | record_expense | create_goal
  final String status; // pending | confirmed | cancelled
  final String summary;
  final Map<String, dynamic> payload;

  const PendingActionModel({
    required this.actionId,
    required this.actionType,
    required this.status,
    required this.summary,
    required this.payload,
  });

  PendingActionModel copyWith({String? status, Map<String, dynamic>? payload}) {
    return PendingActionModel(
      actionId: actionId,
      actionType: actionType,
      status: status ?? this.status,
      summary: summary,
      payload: payload ?? this.payload,
    );
  }

  factory PendingActionModel.fromJson(Map<String, dynamic> json) {
    return PendingActionModel(
      actionId: json['action_id']?.toString() ?? '',
      actionType: json['action_type']?.toString() ?? 'record_expense',
      status: json['status']?.toString() ?? 'pending',
      summary: json['summary']?.toString() ?? '',
      payload: (json['payload'] as Map<String, dynamic>?) ?? {},
    );
  }
}

class ChatMessageModel {
  final String id;
  final String sessionId;
  final String role; // user | assistant
  final String content;
  final DateTime timestamp;
  final NLUInfoModel? nlu;
  final PendingActionModel? pendingAction;
  final Map<String, dynamic>? richData;

  const ChatMessageModel({
    required this.id,
    required this.sessionId,
    required this.role,
    required this.content,
    required this.timestamp,
    this.nlu,
    this.pendingAction,
    this.richData,
  });

  bool get isUser => role == 'user';

  ChatMessageModel copyWith({PendingActionModel? pendingAction}) {
    return ChatMessageModel(
      id: id,
      sessionId: sessionId,
      role: role,
      content: content,
      timestamp: timestamp,
      nlu: nlu,
      pendingAction: pendingAction ?? this.pendingAction,
      richData: richData,
    );
  }

  factory ChatMessageModel.fromJson(Map<String, dynamic> json) {
    return ChatMessageModel(
      id: json['id']?.toString() ?? '',
      sessionId: json['session_id']?.toString() ?? '',
      role: json['role']?.toString() ?? 'assistant',
      content: json['content']?.toString() ?? '',
      timestamp: DateTime.tryParse(json['timestamp']?.toString() ?? '') ?? DateTime.now(),
      nlu: json['nlu'] is Map<String, dynamic>
          ? NLUInfoModel.fromJson(json['nlu'] as Map<String, dynamic>)
          : null,
      pendingAction: json['pending_action'] is Map<String, dynamic>
          ? PendingActionModel.fromJson(json['pending_action'] as Map<String, dynamic>)
          : null,
      richData: json['rich_data'] as Map<String, dynamic>?,
    );
  }
}

class ChatSessionModel {
  final String id;
  final String title;
  final int messageCount;
  final String? lastMessagePreview;
  final DateTime updatedAt;

  const ChatSessionModel({
    required this.id,
    required this.title,
    required this.messageCount,
    this.lastMessagePreview,
    required this.updatedAt,
  });

  factory ChatSessionModel.fromJson(Map<String, dynamic> json) {
    return ChatSessionModel(
      id: json['id']?.toString() ?? '',
      title: json['title']?.toString() ?? 'Obrolan Baru',
      messageCount: (json['message_count'] as num?)?.toInt() ?? 0,
      lastMessagePreview: json['last_message_preview']?.toString(),
      updatedAt: DateTime.tryParse(json['updated_at']?.toString() ?? '') ?? DateTime.now(),
    );
  }
}
