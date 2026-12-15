import 'package:flutter/material.dart';

import '../providers/smart_home_provider.dart';

Future<void> controlDeviceWithFeedback(
  BuildContext context,
  SmartHomeProvider provider,
  String deviceName,
  String deviceId,
  bool value,
) async {
  try {
    final changed = await provider.setDeviceState(deviceId, value);
    if (changed && context.mounted) {
      final message = provider.mode == DataMode.demo
          ? '$deviceName đã đổi trạng thái trong chế độ demo.'
          : '$deviceName đã ${value ? 'bật' : 'tắt'} thành công.';
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(message)),
      );
    }
  } on Exception catch (error) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Không thể điều khiển $deviceName: $error')),
      );
    }
  }
}
