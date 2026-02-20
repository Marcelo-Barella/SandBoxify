import io

from sandboxify.api import create_app
from sandboxify.errors import ConflictError, NotFoundError


class FakeOrchestrator:
    def __init__(self) -> None:
        self._record = {
            "id": "sbx-a1b2c3",
            "status": "running",
            "port": 4000,
            "url": "http://localhost:4000",
            "containers": {
                "frontend": "sbx-a1b2c3-frontend",
                "backend": "sbx-a1b2c3-backend",
            },
            "frontend_branch": "feature/new-dashboard",
            "backend_branch": "feature/api-v2",
        }

    def create_sandbox(self, request):
        return self._record

    def list_sandboxes(self):
        return [self._record]

    def get_sandbox(self, sandbox_id: str):
        if sandbox_id != self._record["id"]:
            raise NotFoundError(f"Sandbox {sandbox_id} was not found.")
        return self._record

    def destroy_sandbox(self, sandbox_id: str):
        if sandbox_id != self._record["id"]:
            raise NotFoundError(f"Sandbox {sandbox_id} was not found.")
        return {"id": sandbox_id, "status": "destroyed"}


class ConflictCreateOrchestrator(FakeOrchestrator):
    def create_sandbox(self, request):
        raise ConflictError("Port 4000 is already assigned to another sandbox.")


class UnexpectedFailureOrchestrator(FakeOrchestrator):
    def list_sandboxes(self):
        raise RuntimeError("unexpected failure")


def test_post_sandbox_returns_201() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.post(
        "/sandbox",
        json={
            "frontend_branch": "feature/new-dashboard",
            "backend_branch": "feature/api-v2",
            "port": 4000,
        },
    )
    assert response.status_code == 201
    body = response.get_json()
    assert body["id"] == "sbx-a1b2c3"
    assert body["status"] == "running"


def test_post_sandbox_rejects_sql_dump_json() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.post(
        "/sandbox",
        json={
            "frontend_branch": "feature/new-dashboard",
            "backend_branch": "feature/api-v2",
            "port": 4000,
            "sql_dump": "dump.sql",
        },
    )
    assert response.status_code == 422
    assert response.get_json() == {"error": "SQL dump import is not yet supported."}


def test_post_sandbox_rejects_sql_dump_multipart() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.post(
        "/sandbox",
        data={
            "frontend_branch": "feature/new-dashboard",
            "backend_branch": "feature/api-v2",
            "port": "4000",
            "sql_dump": (io.BytesIO(b"test"), "dump.sql"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 422
    assert response.get_json() == {"error": "SQL dump import is not yet supported."}


def test_get_sandboxes_returns_list() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.get("/sandboxes")
    assert response.status_code == 200
    body = response.get_json()
    assert len(body["sandboxes"]) == 1
    assert body["sandboxes"][0]["id"] == "sbx-a1b2c3"


def test_get_sandbox_not_found_returns_404() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.get("/sandbox/sbx-missing")
    assert response.status_code == 404


def test_delete_sandbox_returns_destroyed() -> None:
    app = create_app(orchestrator=FakeOrchestrator())
    client = app.test_client()
    response = client.delete("/sandbox/sbx-a1b2c3")
    assert response.status_code == 200
    assert response.get_json() == {"id": "sbx-a1b2c3", "status": "destroyed"}


def test_post_sandbox_conflict_returns_409() -> None:
    app = create_app(orchestrator=ConflictCreateOrchestrator())
    client = app.test_client()
    response = client.post(
        "/sandbox",
        json={
            "frontend_branch": "feature/new-dashboard",
            "backend_branch": "feature/api-v2",
            "port": 4000,
        },
    )
    assert response.status_code == 409
    assert response.get_json() == {"error": "Port 4000 is already assigned to another sandbox."}


def test_get_sandboxes_unexpected_error_returns_500() -> None:
    app = create_app(orchestrator=UnexpectedFailureOrchestrator())
    client = app.test_client()
    response = client.get("/sandboxes")
    assert response.status_code == 500
    assert response.get_json() == {"error": "unexpected failure"}
