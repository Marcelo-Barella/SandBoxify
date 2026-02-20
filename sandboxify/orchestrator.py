import json
import shutil
import uuid
from pathlib import Path

from sandboxify.config import AppConfig, get_config
from sandboxify.docker_ops import DockerManager
from sandboxify.docker_templates import build_backend_dockerfile, build_frontend_dockerfile
from sandboxify.errors import ConflictError, DockerOperationError, NotFoundError
from sandboxify.git_ops import clone_branch
from sandboxify.models import ContainerNames, CreateSandboxRequest, SandboxRecord
from sandboxify.state import SandboxState


class SandboxOrchestrator:
    def __init__(
        self,
        *,
        config: AppConfig | None = None,
        state: SandboxState | None = None,
        docker_manager: DockerManager | None = None,
    ) -> None:
        self._config = config or get_config()
        self._state = state or SandboxState()
        self._docker = docker_manager or DockerManager()
        self._config.sandboxes_dir.mkdir(parents=True, exist_ok=True)

    def create_sandbox(self, request: CreateSandboxRequest) -> dict[str, object]:
        if any(record.port == request.port for record in self._state.list()):
            raise ConflictError(f"Port {request.port} is already assigned to another sandbox.")
        sandbox_id = self._build_sandbox_id()
        root_dir = self._config.sandboxes_dir / sandbox_id
        frontend_dir = root_dir / "app"
        backend_dir = root_dir / "api-sigasoft"
        container_names = ContainerNames(
            frontend=f"{sandbox_id}-frontend",
            backend=f"{sandbox_id}-backend",
        )
        network_name = f"{sandbox_id}-net"
        backend_image = f"sandboxify/{sandbox_id}-backend:latest"
        frontend_image = f"sandboxify/{sandbox_id}-frontend:latest"
        labels = {"sandboxify.id": sandbox_id}
        root_created = False
        network_created = False
        frontend_started = False
        backend_started = False
        try:
            root_dir.mkdir(parents=True, exist_ok=False)
            root_created = True
            clone_branch(self._config.frontend_remote, request.frontend_branch, frontend_dir)
            clone_branch(self._config.backend_remote, request.backend_branch, backend_dir)
            frontend_script = self._detect_frontend_script(frontend_dir)
            self._write_backend_env(backend_dir, sandbox_id)
            self._write_dockerfiles(frontend_dir, backend_dir)
            self._docker.create_network(network_name, labels=labels)
            network_created = True
            self._docker.build_image(
                context_path=backend_dir,
                dockerfile=self._config.backend_dockerfile_name,
                tag=backend_image,
                labels=labels,
            )
            self._docker.run_container(
                name=container_names.backend,
                image=backend_image,
                network_name=network_name,
                environment=self._backend_runtime_env(sandbox_id),
                labels=labels,
            )
            backend_started = True
            self._docker.build_image(
                context_path=frontend_dir,
                dockerfile=self._config.frontend_dockerfile_name,
                tag=frontend_image,
                labels=labels,
            )
            self._docker.run_container(
                name=container_names.frontend,
                image=frontend_image,
                network_name=network_name,
                environment=self._frontend_runtime_env(container_names.backend, frontend_script),
                labels=labels,
                ports={f"{self._config.frontend_internal_port}/tcp": request.port},
            )
            frontend_started = True
            record = SandboxRecord(
                sandbox_id=sandbox_id,
                status="running",
                port=request.port,
                url=f"http://localhost:{request.port}",
                frontend_branch=request.frontend_branch,
                backend_branch=request.backend_branch,
                network_name=network_name,
                frontend_image=frontend_image,
                backend_image=backend_image,
                containers=container_names,
                root_dir=root_dir,
                frontend_dir=frontend_dir,
                backend_dir=backend_dir,
            )
            self._state.add(record)
            return record.to_dict()
        except Exception:
            self._rollback(
                sandbox_id=sandbox_id,
                root_dir=root_dir,
                network_name=network_name,
                containers=container_names,
                root_created=root_created,
                network_created=network_created,
                frontend_started=frontend_started,
                backend_started=backend_started,
            )
            raise

    def list_sandboxes(self) -> list[dict[str, object]]:
        records = self._state.list()
        results: list[dict[str, object]] = []
        for record in records:
            status = self._calculate_status(record)
            record.status = status
            results.append(record.to_dict())
        return results

    def get_sandbox(self, sandbox_id: str) -> dict[str, object]:
        record = self._state.get(sandbox_id)
        if record is None:
            raise NotFoundError(f"Sandbox {sandbox_id} was not found.")
        record.status = self._calculate_status(record)
        return record.to_dict()

    def destroy_sandbox(self, sandbox_id: str) -> dict[str, object]:
        record = self._state.get(sandbox_id)
        if record is None:
            raise NotFoundError(f"Sandbox {sandbox_id} was not found.")
        self._destroy_resources(record)
        self._state.remove(sandbox_id)
        return {"id": sandbox_id, "status": "destroyed"}

    def _rollback(
        self,
        *,
        sandbox_id: str,
        root_dir: Path,
        network_name: str,
        containers: ContainerNames,
        root_created: bool,
        network_created: bool,
        frontend_started: bool,
        backend_started: bool,
    ) -> None:
        if frontend_started:
            self._docker.remove_container(containers.frontend)
        if backend_started:
            self._docker.remove_container(containers.backend)
        if network_created:
            self._docker.remove_network(network_name)
            self._docker.remove_labeled_volumes(sandbox_id)
        if root_created and root_dir.exists():
            shutil.rmtree(root_dir, ignore_errors=True)

    def _destroy_resources(self, record: SandboxRecord) -> None:
        self._docker.remove_container(record.containers.frontend)
        self._docker.remove_container(record.containers.backend)
        self._docker.remove_network(record.network_name)
        self._docker.remove_labeled_volumes(record.sandbox_id)
        shutil.rmtree(record.root_dir, ignore_errors=True)

    def _build_sandbox_id(self) -> str:
        return f"sbx-{uuid.uuid4().hex[:6]}"

    def _write_dockerfiles(self, frontend_dir: Path, backend_dir: Path) -> None:
        backend_dockerfile = backend_dir / self._config.backend_dockerfile_name
        frontend_dockerfile = frontend_dir / self._config.frontend_dockerfile_name
        backend_dockerfile.write_text(build_backend_dockerfile(), encoding="utf-8")
        frontend_dockerfile.write_text(build_frontend_dockerfile(), encoding="utf-8")

    def _write_backend_env(self, backend_dir: Path, sandbox_id: str) -> None:
        db_name = f"{self._config.default_db_database_prefix}_{sandbox_id.replace('-', '_')}"
        db_host = f"{sandbox_id}-mysql"
        env_lines = [
            "APP_NAME=Sandboxify",
            "APP_ENV=local",
            "APP_KEY=",
            "APP_DEBUG=true",
            "APP_URL=http://localhost",
            "LOG_CHANNEL=stack",
            "DB_CONNECTION=mysql",
            f"DB_HOST={db_host}",
            f"DB_PORT={self._config.default_db_port}",
            f"DB_DATABASE={db_name}",
            f"DB_USERNAME={self._config.default_db_username}",
            f"DB_PASSWORD={self._config.default_db_password}",
            "CACHE_DRIVER=file",
            "SESSION_DRIVER=file",
            "QUEUE_CONNECTION=sync",
            "REDIS_HOST=127.0.0.1",
            "REDIS_PASSWORD=null",
            "REDIS_PORT=6379",
        ]
        (backend_dir / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

    def _backend_runtime_env(self, sandbox_id: str) -> dict[str, str]:
        db_name = f"{self._config.default_db_database_prefix}_{sandbox_id.replace('-', '_')}"
        db_host = f"{sandbox_id}-mysql"
        return {
            "APP_ENV": "local",
            "APP_DEBUG": "true",
            "DB_CONNECTION": "mysql",
            "DB_HOST": db_host,
            "DB_PORT": str(self._config.default_db_port),
            "DB_DATABASE": db_name,
            "DB_USERNAME": self._config.default_db_username,
            "DB_PASSWORD": self._config.default_db_password,
            "CACHE_DRIVER": "file",
            "SESSION_DRIVER": "file",
            "QUEUE_CONNECTION": "sync",
        }

    def _frontend_runtime_env(self, backend_container_name: str, npm_script: str) -> dict[str, str]:
        api_url = f"http://{backend_container_name}:{self._config.backend_internal_port}"
        return {
            "NPM_SCRIPT": npm_script,
            "HOST": "0.0.0.0",
            "PORT": str(self._config.frontend_internal_port),
            "NUXT_PUBLIC_API_BASE_URL": api_url,
            "NUXT_PUBLIC_API_URL": api_url,
            "API_BASE_URL": api_url,
        }

    def _detect_frontend_script(self, frontend_dir: Path) -> str:
        package_json_path = frontend_dir / "package.json"
        if not package_json_path.exists():
            raise DockerOperationError("Frontend repository does not contain package.json.")
        raw = package_json_path.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        scripts = parsed.get("scripts")
        if not isinstance(scripts, dict):
            raise DockerOperationError("Frontend repository does not provide npm scripts.")
        for candidate in ("dev", "start", "preview"):
            if candidate in scripts:
                return candidate
        raise DockerOperationError("Frontend repository must provide dev/start/preview script.")

    def _calculate_status(self, record: SandboxRecord) -> str:
        frontend_status = self._docker.container_status(record.containers.frontend)
        backend_status = self._docker.container_status(record.containers.backend)
        if frontend_status == "running" and backend_status == "running":
            return "running"
        if frontend_status == "missing" and backend_status == "missing":
            return "destroyed"
        return "degraded"
