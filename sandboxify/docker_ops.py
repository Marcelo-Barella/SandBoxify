from pathlib import Path

import docker
from docker.errors import APIError, BuildError, NotFound

from sandboxify.errors import ConflictError, DockerOperationError


class DockerManager:
    def __init__(self) -> None:
        self._client = docker.from_env()

    def create_network(self, name: str, labels: dict[str, str]) -> None:
        try:
            self._client.networks.create(name=name, driver="bridge", labels=labels)
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc

    def remove_network(self, name: str) -> None:
        try:
            network = self._client.networks.get(name)
            network.remove()
        except NotFound:
            return
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc

    def build_image(
        self,
        context_path: Path,
        dockerfile: str,
        tag: str,
        labels: dict[str, str],
    ) -> None:
        try:
            self._client.images.build(
                path=str(context_path),
                dockerfile=dockerfile,
                tag=tag,
                labels=labels,
            )
        except BuildError as exc:
            raise DockerOperationError(str(exc)) from exc
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc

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
        try:
            self._client.containers.run(
                image=image,
                name=name,
                detach=True,
                auto_remove=True,
                network=network_name,
                environment=environment,
                labels=labels,
                ports=ports,
            )
        except APIError as exc:
            message = str(exc)
            if "port is already allocated" in message.lower():
                raise ConflictError(message) from exc
            raise DockerOperationError(message) from exc

    def container_status(self, name: str) -> str:
        try:
            container = self._client.containers.get(name)
            container.reload()
            return container.status
        except NotFound:
            return "missing"
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc

    def remove_container(self, name: str) -> None:
        try:
            container = self._client.containers.get(name)
            container.remove(force=True)
        except NotFound:
            return
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc

    def remove_labeled_volumes(self, sandbox_id: str) -> None:
        try:
            volumes = self._client.volumes.list(filters={"label": f"sandboxify.id={sandbox_id}"})
            for volume in volumes:
                volume.remove(force=True)
        except APIError as exc:
            raise DockerOperationError(str(exc)) from exc
