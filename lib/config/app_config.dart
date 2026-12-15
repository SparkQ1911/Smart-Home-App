class AppConfig {
  const AppConfig._();

  static const apiBaseUrl = String.fromEnvironment(
    'SMART_HOME_SERVER_URL',
    defaultValue: 'http://127.0.0.1:8080',
  );
}
