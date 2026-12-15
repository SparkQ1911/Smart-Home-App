import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/smart_home_provider.dart';
import '../services/api_service.dart';

// The chon che do Tay / Tu dong cho den nha bep va dat nguong nhiet do (them 2026-12-15).
// Bam "Gui" -> server -> Adafruit IO -> ESP32; dong trang thai hien che do ESP32 bao ve.
class AutoModeCard extends StatefulWidget {
  const AutoModeCard({super.key});

  @override
  State<AutoModeCard> createState() => _AutoModeCardState();
}

class _AutoModeCardState extends State<AutoModeCard> {
  final _thresholdController = TextEditingController();
  bool? _chosenAuto; // null = chua chon gi, lay theo ESP32
  bool _filledFromDevice = false;

  @override
  void dispose() {
    _thresholdController.dispose();
    super.dispose();
  }

  String _format(double value) =>
      value.toStringAsFixed(1).replaceAll('.', ',');

  Future<void> _send(SmartHomeProvider provider, bool isAuto) async {
    final text = _thresholdController.text.trim().replaceAll(',', '.');
    final threshold = double.tryParse(text);
    final messenger = ScaffoldMessenger.of(context);
    if (threshold == null || threshold < 0 || threshold > 80) {
      messenger.showSnackBar(
        const SnackBar(content: Text('Ngưỡng phải là số từ 0 đến 80 °C.')),
      );
      return;
    }
    try {
      await provider.setAutoMode(isAuto: isAuto, threshold: threshold);
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            'Đã gửi: ${isAuto ? 'Tự động' : 'Tay'}, ngưỡng ${_format(threshold)} °C. '
            'Đang chờ ESP32 xác nhận.',
          ),
        ),
      );
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<SmartHomeProvider>();
    final state = provider.autoMode;
    final theme = Theme.of(context);

    if (!_filledFromDevice && state?.threshold != null) {
      _thresholdController.text = _format(state!.threshold!);
      _filledFromDevice = true;
    }
    if (_thresholdController.text.isEmpty) {
      _thresholdController.text = '30,0';
    }
    final selectedAuto = _chosenAuto ?? state?.isAuto ?? false;

    String status;
    Color? statusColor;
    if (state == null || !state.available) {
      status = provider.autoModeError ?? 'Server chưa nối Adafruit IO.';
      statusColor = Colors.red.shade700;
    } else if (state.isPending) {
      status = 'Đang chờ ESP32 xác nhận: '
          '${state.pendingMode == 'TUDONG' ? 'Tự động' : 'Tay'}, '
          'ngưỡng ${_format(state.pendingThreshold ?? 0)} °C…';
      statusColor = Colors.orange.shade800;
    } else if (state.mode == null) {
      status = 'Chưa nhận chế độ từ ESP32 (Wokwi đang chạy chưa?).';
      statusColor = Colors.red.shade700;
    } else {
      status = 'ESP32 đang chạy: '
          '${state.isAuto ? 'Tự động' : 'Tay'}, '
          'ngưỡng ${_format(state.threshold ?? 0)} °C';
      statusColor = Colors.green.shade800;
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.thermostat_auto_outlined),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Chế độ đèn nhà bếp',
                    style: theme.textTheme.titleMedium
                        ?.copyWith(fontWeight: FontWeight.w800),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Tự động: nóng hơn ngưỡng thì đèn nhà bếp tự bật, '
              'mát hơn ngưỡng 1 °C thì tự tắt.',
              style: theme.textTheme.bodySmall,
            ),
            const SizedBox(height: 10),
            SegmentedButton<bool>(
              segments: const [
                ButtonSegment(
                  value: false,
                  label: Text('Tay'),
                  icon: Icon(Icons.touch_app_outlined),
                ),
                ButtonSegment(
                  value: true,
                  label: Text('Tự động'),
                  icon: Icon(Icons.auto_mode),
                ),
              ],
              selected: {selectedAuto},
              onSelectionChanged: provider.isSendingAutoMode
                  ? null
                  : (value) => setState(() => _chosenAuto = value.first),
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _thresholdController,
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                    decoration: const InputDecoration(
                      labelText: 'Ngưỡng nhiệt độ',
                      suffixText: '°C',
                      isDense: true,
                      border: OutlineInputBorder(),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                FilledButton.icon(
                  // theme cua app dat nut rong het co; o day nut nam canh o nhap nen phai gioi han
                  style: FilledButton.styleFrom(minimumSize: const Size(96, 48)),
                  onPressed: provider.isSendingAutoMode
                      ? null
                      : () => _send(provider, selectedAuto),
                  icon: provider.isSendingAutoMode
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.send),
                  label: const Text('Gửi'),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              status,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: statusColor,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
