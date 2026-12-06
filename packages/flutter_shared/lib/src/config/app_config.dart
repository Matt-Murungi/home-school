/// Deployment environment, selected at build time with
/// `--dart-define=HS_ENV=dev|staging|prod`.
enum AppEnv { dev, staging, prod }

/// Non-secret runtime configuration. Never put API keys or secrets here: the
/// apps only ever hold the public Appwrite endpoint and project id.
class AppConfig {
  const AppConfig({
    required this.env,
    required this.endpoint,
    required this.projectId,
    this.coreUrl = '',
    this.demo = false,
  });

  final AppEnv env;
  final String endpoint;
  final String projectId;

  /// Base URL of the core service (`https://...`, no trailing slash): where
  /// the phone sign-in calls go. Public, never a secret.
  final String coreUrl;

  /// Local connected demo: use the demo auth/API against [coreUrl] instead of
  /// Appwrite. Dev only; set with `--dart-define=HS_DEMO=1`.
  final bool demo;

  static const _env = String.fromEnvironment('HS_ENV');
  static const _endpoint = String.fromEnvironment('HS_APPWRITE_ENDPOINT');
  static const _project = String.fromEnvironment('HS_APPWRITE_PROJECT');
  static const _coreUrl = String.fromEnvironment('HS_CORE_URL');
  static const _demo = String.fromEnvironment('HS_DEMO');

  /// Reads `--dart-define` values (defaults to dev when absent).
  factory AppConfig.fromEnvironment() => AppConfig.parse(
    env: _env,
    endpoint: _endpoint,
    projectId: _project,
    coreUrl: _coreUrl,
    demo: _demo == '1',
  );

  factory AppConfig.parse({
    required String env,
    required String endpoint,
    required String projectId,
    String coreUrl = '',
    bool demo = false,
  }) {
    final parsed = switch (env) {
      '' || 'dev' => AppEnv.dev,
      'staging' => AppEnv.staging,
      'prod' => AppEnv.prod,
      _ => throw FormatException(
        'Unknown HS_ENV "$env" (use dev, staging or prod)',
      ),
    };
    if (parsed != AppEnv.dev) {
      if (!endpoint.startsWith('https://')) {
        throw FormatException(
          'HS_APPWRITE_ENDPOINT must be https for ${parsed.name}',
        );
      }
      if (projectId.isEmpty) {
        throw FormatException(
          'HS_APPWRITE_PROJECT is required for ${parsed.name}',
        );
      }
    }
    if (parsed != AppEnv.dev && !coreUrl.startsWith('https://')) {
      throw FormatException('HS_CORE_URL must be https for ${parsed.name}');
    }
    if (demo && parsed != AppEnv.dev) {
      throw FormatException('HS_DEMO is a local development option only');
    }
    return AppConfig(
      env: parsed,
      endpoint: endpoint,
      projectId: projectId,
      coreUrl: coreUrl.endsWith('/')
          ? coreUrl.substring(0, coreUrl.length - 1)
          : coreUrl,
      demo: demo,
    );
  }

  @override
  String toString() =>
      'AppConfig(${env.name}, $endpoint, project=$projectId, core=$coreUrl)';
}
