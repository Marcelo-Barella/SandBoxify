import re
from collections.abc import Mapping
from typing import Any

from flask import Request

from sandboxify.errors import BadRequestError, UnprocessableError
from sandboxify.models import CreateSandboxRequest

BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9._/\-]+$")


def parse_create_request(request: Request) -> CreateSandboxRequest:
    if "sql_dump" in request.files or "sql_dump" in request.form:
        raise UnprocessableError("SQL dump import is not yet supported.")
    payload: dict[str, Any] = {}
    if request.is_json:
        parsed_json = request.get_json(silent=True)
        if parsed_json is None:
            payload = {}
        elif not isinstance(parsed_json, dict):
            raise BadRequestError("Request body must be a JSON object.")
        else:
            payload = parsed_json
    else:
        payload = request.form.to_dict(flat=True)
    if "sql_dump" in payload:
        raise UnprocessableError("SQL dump import is not yet supported.")
    return validate_create_payload(payload)


def validate_create_payload(payload: Mapping[str, Any]) -> CreateSandboxRequest:
    frontend_branch = _require_branch(payload, "frontend_branch")
    backend_branch = _require_branch(payload, "backend_branch")
    port = _require_port(payload, "port")
    return CreateSandboxRequest(
        frontend_branch=frontend_branch,
        backend_branch=backend_branch,
        port=port,
    )


def _require_branch(payload: Mapping[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise BadRequestError(f"{key} is required and must be a string.")
    branch = value.strip()
    if not branch:
        raise BadRequestError(f"{key} is required and must be a string.")
    if not BRANCH_PATTERN.fullmatch(branch):
        raise BadRequestError(f"{key} contains invalid characters.")
    return branch


def _require_port(payload: Mapping[str, Any], key: str) -> int:
    value = payload.get(key)
    if value is None:
        raise BadRequestError("port is required and must be an integer.")
    if isinstance(value, bool):
        raise BadRequestError("port is required and must be an integer.")
    if isinstance(value, str):
        if not value.isdigit():
            raise BadRequestError("port is required and must be an integer.")
        parsed = int(value)
    elif isinstance(value, int):
        parsed = value
    else:
        raise BadRequestError("port is required and must be an integer.")
    if parsed < 1 or parsed > 65535:
        raise BadRequestError("port must be between 1 and 65535.")
    return parsed
