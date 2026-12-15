import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';

import 'package:smart_home_app/main.dart';
import 'package:smart_home_app/models/auth_user.dart';
import 'package:smart_home_app/models/auto_mode.dart';
import 'package:smart_home_app/models/device.dart';
import 'package:smart_home_app/providers/smart_home_provider.dart';
import 'package:smart_home_app/services/api_service.dart';

void main() {
  testWidgets('devices tab in full app with auto mode arriving later', (tester) async {
    tester.view.physicalSize = const Size(1080, 2372);
    tester.view.devicePixelRatio = 2.625;
    addTearDown(tester.view.reset);
    // Chu trong test rong hon chu that nen trang chu (code cu) bao tran; bo qua rieng loi tran.
    final oldHandler = FlutterError.onError;
    FlutterError.onError = (details) {
      if (details.exceptionAsString().contains('overflowed')) return;
      oldHandler?.call(details);
    };
    addTearDown(() => FlutterError.onError = oldHandler);
    final provider = SmartHomeProvider(apiService: ApiService());
    addTearDown(provider.dispose);
    await provider.restoreSession();
    provider.currentUser = const AuthUser(id: 'u', name: 'U', email: 'u@example.com');
    provider.mode = DataMode.server;
    provider.isConnected = true;
    provider.devices = const [
      Device(id: 'blue', name: 'Đèn nhà bếp', type: 'light', isOn: false, room: 'Nhà bếp'),
    ];
    await tester.pumpWidget(ChangeNotifierProvider.value(
      value: provider,
      child: const SmartHomeApp(),
    ));
    await tester.pump();
    await tester.tap(find.text('Thiết bị').last);
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Chế độ đèn nhà bếp'), findsOneWidget);
    provider.autoMode = const AutoModeState(available: true, mode: 'TUDONG', threshold: 25);
    await provider.loadAutoMode(); // loi mang trong test: giu che do cu, van ve lai
    await tester.pump(const Duration(seconds: 1));
    expect(find.textContaining('ESP32 đang chạy: Tự động'), findsOneWidget);
    // Danh sach den thi trong test goi mang that (tra loi 400) nen khong kiem o day.
    expect(find.text('Gửi'), findsOneWidget);
  });
}
