class AuthUser {
  const AuthUser({
    required this.id,
    required this.name,
    required this.email,
    this.role = 'user',
  });

  final String id;
  final String name;
  final String email;
  final String role;

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    final id = json['id'];
    final name = json['name'];
    final email = json['email'];
    final role = json['role'] ?? 'user';
    if (id is! String ||
        name is! String ||
        email is! String ||
        role is! String ||
        role.isEmpty) {
      throw const FormatException('Thông tin tài khoản không hợp lệ.');
    }
    return AuthUser(id: id, name: name, email: email, role: role);
  }
}
