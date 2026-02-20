from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    frontend_remote: str = "https://github.com/Sigasoft-CRM/app.git"
    backend_remote: str = "https://github.com/Sigasoft-CRM/api-sigasoft.git"
    sandboxes_dir: Path = Path("/workspace/sandboxes")
    backend_internal_port: int = 8000
    frontend_internal_port: int = 3000
    default_db_port: int = 3306
    default_db_database_prefix: str = "sandbox"
    default_db_username: str = "sandbox"
    default_db_password: str = "sandbox"
    backend_dockerfile_name: str = "Dockerfile.sandboxify"
    frontend_dockerfile_name: str = "Dockerfile.sandboxify"


def get_config() -> AppConfig:
    return AppConfig()
