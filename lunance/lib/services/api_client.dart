import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../core/app_config.dart';

class ApiException implements Exception {
  final int statusCode;
  final String message;

  ApiException(this.statusCode, this.message);

  @override
  String toString() => message;
}

class ApiClient {
  static const String _tokenKey = 'lunance_jwt_token';
  String? _token;

  String? get token => _token;

  Future<void> loadToken() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString(_tokenKey);
  }

  Future<void> saveToken(String token) async {
    _token = token;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_tokenKey, token);
  }

  Future<void> clearToken() async {
    _token = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_tokenKey);
  }

  Map<String, String> _headers({bool auth = true}) {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    if (auth && _token != null && _token!.isNotEmpty) {
      headers['Authorization'] = 'Bearer $_token';
    }
    return headers;
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final base = Uri.parse('${AppConfig.baseUrl}$path');
    if (query == null || query.isEmpty) return base;
    return base.replace(queryParameters: query);
  }

  dynamic _parseResponse(http.Response res) {
    final raw = utf8.decode(res.bodyBytes);
    dynamic decoded;
    if (raw.isNotEmpty) {
      try {
        decoded = jsonDecode(raw);
      } catch (_) {
        decoded = raw;
      }
    }
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return decoded;
    }
    String msg = 'Terjadi kesalahan (${res.statusCode})';
    if (decoded is Map<String, dynamic> && decoded['detail'] != null) {
      final detail = decoded['detail'];
      if (detail is String) {
        msg = detail;
      } else if (detail is List && detail.isNotEmpty) {
        final first = detail.first;
        msg = first is Map ? (first['msg']?.toString() ?? msg) : first.toString();
      }
    }
    throw ApiException(res.statusCode, msg);
  }

  Future<dynamic> get(String path, {Map<String, String>? query, bool auth = true}) async {
    final res = await http
        .get(_uri(path, query), headers: _headers(auth: auth))
        .timeout(const Duration(seconds: 20));
    return _parseResponse(res);
  }

  Future<dynamic> post(String path, {Map<String, dynamic>? body, bool auth = true}) async {
    final res = await http
        .post(
          _uri(path),
          headers: _headers(auth: auth),
          body: body != null ? jsonEncode(body) : null,
        )
        .timeout(const Duration(seconds: 30));
    return _parseResponse(res);
  }

  Future<dynamic> put(String path, {Map<String, dynamic>? body, bool auth = true}) async {
    final res = await http
        .put(
          _uri(path),
          headers: _headers(auth: auth),
          body: body != null ? jsonEncode(body) : null,
        )
        .timeout(const Duration(seconds: 20));
    return _parseResponse(res);
  }

  Future<dynamic> delete(String path, {bool auth = true}) async {
    final res = await http
        .delete(_uri(path), headers: _headers(auth: auth))
        .timeout(const Duration(seconds: 20));
    return _parseResponse(res);
  }

  Future<Uint8List> downloadBytes(String path, {Map<String, String>? query}) async {
    final res = await http
        .get(_uri(path, query), headers: _headers(auth: true))
        .timeout(const Duration(seconds: 30));
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return res.bodyBytes;
    }
    throw ApiException(res.statusCode, 'Gagal mengunduh file (${res.statusCode})');
  }
}

final apiClient = ApiClient();
