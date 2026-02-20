from flask import Flask, jsonify
from flask import request as flask_request

from sandboxify.errors import SandboxifyError
from sandboxify.orchestrator import SandboxOrchestrator
from sandboxify.validation import parse_create_request


def create_app(orchestrator: SandboxOrchestrator | None = None) -> Flask:
    app = Flask(__name__)
    service = orchestrator or SandboxOrchestrator()

    @app.errorhandler(SandboxifyError)
    def handle_sandboxify_error(error: SandboxifyError):
        return jsonify({"error": error.message}), error.status_code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        return jsonify({"error": str(error)}), 500

    @app.post("/sandbox")
    def create_sandbox():
        parsed_request = parse_create_request(flask_request)
        payload = service.create_sandbox(parsed_request)
        return jsonify(payload), 201

    @app.get("/sandboxes")
    def list_sandboxes():
        payload = service.list_sandboxes()
        return jsonify({"sandboxes": payload}), 200

    @app.get("/sandbox/<sandbox_id>")
    def get_sandbox(sandbox_id: str):
        payload = service.get_sandbox(sandbox_id)
        return jsonify(payload), 200

    @app.delete("/sandbox/<sandbox_id>")
    def destroy_sandbox(sandbox_id: str):
        payload = service.destroy_sandbox(sandbox_id)
        return jsonify(payload), 200

    return app
