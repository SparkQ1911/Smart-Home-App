// Che do Tay/Tu dong cua den nha bep (them 2026-12-15).
// mode: "TAY" hoac "TUDONG" do ESP32 bao ve; pendingMode: lenh app vua gui, dang cho ESP32 xac nhan.
class AutoModeState {
  const AutoModeState({
    required this.available,
    this.mode,
    this.threshold,
    this.updatedAt,
    this.pendingMode,
    this.pendingThreshold,
  });

  final bool available;
  final String? mode;
  final double? threshold;
  final DateTime? updatedAt;
  final String? pendingMode;
  final double? pendingThreshold;

  bool get isAuto => mode == 'TUDONG';
  bool get isPending => pendingMode != null;

  factory AutoModeState.fromJson(Map<String, dynamic> json) {
    final pending = json['pending'];
    return AutoModeState(
      available: json['available'] == true,
      mode: json['mode'] as String?,
      threshold: (json['threshold'] as num?)?.toDouble(),
      updatedAt: json['updatedAt'] is String
          ? DateTime.tryParse(json['updatedAt'] as String)
          : null,
      pendingMode: pending is Map<String, dynamic> ? pending['mode'] as String? : null,
      pendingThreshold: pending is Map<String, dynamic>
          ? (pending['threshold'] as num?)?.toDouble()
          : null,
    );
  }
}
