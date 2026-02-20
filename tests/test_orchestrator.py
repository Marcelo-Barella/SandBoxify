import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from sandboxify.config import AppConfig
from sandboxify.errors import DockerOperationError
from sandboxify.models import CreateSandboxRequest
from sandboxify.orchestrator import SandboxOrchestrator
from sandboxify.state import SandboxState


@dataclass
class FakeDockerManager:
    fail_on_frontend_run: bool = False
    networks_created: list[str] = field(default_factory=list)
    networks_removed: list[str] = field(default_factory=list)
    builds: list[dict[str, str]] = field(default_factory=list)
    runs: list[dict[str, object]] = field(default_factory=list)
    removed_containers: list[str] = field(default_factory=list)
    removed_volumes_for: list[str] = field(default_factory=list)

    def create_network(self, name: str, labels: dict[str, str]) -> None:
        self.networks_created.append(name)

    def remove_network(self, name: str) -> None:
        self.networks_removed.append(name)

    def build_image(self, context_path: Path, dockerfile: str, tag: str, labels: dict[str, str]) -> None:
        self.builds.append({"path": str(context_path), "dockerfile": dockerfile, "tag": tag})

    def run_container(
        self,
        *,
        name: str,
        image: str,
        network_name: str,
        environment: dict[str, str],
        labels: dict[str, str],
        ports: dict[str, int] | None = None,
    ) -> None:
        self.runs.append(
            {
                "name": name,
                "image": image,
                "network_name": network_name,
                "environment": environment,
                "ports": ports,
            }
        )
        if self.fail_on_frontend_run and name.endswith("-frontend"):
            raise DockerOperationError("frontend failed")

    def container_status(self, name: str) -> str:
        if name in self.removed_containers:
            return "missing"
        return "running"

    def remove_container(self, name: str) -> None:
        self.removed_containers.append(name)

    def remove_labeled_volumes(self, sandbox_id: str) -> None:
        self.removed_volumes_for.append(sandbox_id)


def _fake_clone(remote: str, branch: str, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    if destination.name == "app":
        package_json = {
            "name": "frontend",
            "scripts": {"dev": "nuxt dev"},
        }
        (destination / "package.json").write_text(json.dumps(package_json), encoding="utf-8")
    else:
        (destination / "artisan").write_text("", encoding="utf-8")


def test_orchestrator_create_and_destroy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("sandboxify.orchestrator.clone_branch", _fake_clone)
    fake_docker = FakeDockerManager()
    config = AppConfig(sandboxes_dir=tmp_path / "sandboxes")
    orchestrator = SandboxOrchestrator(config=config, docker_manager=fake_docker, state=SandboxState())
    request = CreateSandboxRequest(frontend_branch="main", backend_branch="main", port=4100)

    created = orchestrator.create_sandbox(request)

    assert created["status"] == "running"
    assert created["port"] == 4100
    assert created["containers"]["backend"].endswith("-backend")
    assert created["containers"]["frontend"].endswith("-frontend")
    assert len(fake_docker.networks_created) == 1
    assert len(fake_docker.builds) == 2
    assert len(fake_docker.runs) == 2
    backend_run = next(run for run in fake_docker.runs if run["name"].endswith("-backend"))
    frontend_run = next(run for run in fake_docker.runs if run["name"].endswith("-frontend"))
    assert backend_run["ports"] is None
    assert frontend_run["ports"] == {"3000/tcp": 4100}
    assert backend_run["environment"]["APP_ENV"] == "local"
    assert backend_run["environment"]["APP_DEBUG"] == "true"

    sandbox_id = str(created["id"])
    root = config.sandboxes_dir / sandbox_id
    assert root.exists()
    assert (root / "api-sigasoft" / ".env").exists()
    assert (root / "app" / config.frontend_dockerfile_name).exists()
    assert (root / "api-sigasoft" / config.backend_dockerfile_name).exists()

    destroyed = orchestrator.destroy_sandbox(sandbox_id)
    assert destroyed == {"id": sandbox_id, "status": "destroyed"}
    assert not root.exists()
    assert any(name.endswith("-frontend") for name in fake_docker.removed_containers)
    assert any(name.endswith("-backend") for name in fake_docker.removed_containers)
    assert fake_docker.removed_volumes_for == [sandbox_id]


def test_orchestrator_rolls_back_on_frontend_start_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr("sandboxify.orchestrator.clone_branch", _fake_clone)
    fake_docker = FakeDockerManager(fail_on_frontend_run=True)
    config = AppConfig(sandboxes_dir=tmp_path / "sandboxes")
    orchestrator = SandboxOrchestrator(config=config, docker_manager=fake_docker, state=SandboxState())
    request = CreateSandboxRequest(frontend_branch="main", backend_branch="main", port=4200)

    with pytest.raises(DockerOperationError):
        orchestrator.create_sandbox(request)

    assert len(fake_docker.networks_created) == 1
    assert len(fake_docker.networks_removed) == 1
    assert any(name.endswith("-backend") for name in fake_docker.removed_containers)
    assert any(name.endswith("-frontend") for name in fake_docker.removed_containers)
    assert not any((config.sandboxes_dir).iterdir())
