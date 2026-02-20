import io

import pytest
from flask import Flask, request

from sandboxify.errors import BadRequestError, UnprocessableError
from sandboxify.validation import parse_create_request, validate_create_payload


def test_validate_create_payload_success() -> None:
    payload = {
        "frontend_branch": "feature/new-dashboard",
        "backend_branch": "feature/api-v2",
        "port": 4000,
    }
    parsed = validate_create_payload(payload)
    assert parsed.frontend_branch == "feature/new-dashboard"
    assert parsed.backend_branch == "feature/api-v2"
    assert parsed.port == 4000


def test_validate_create_payload_missing_frontend_branch() -> None:
    payload = {"backend_branch": "x", "port": 4000}
    with pytest.raises(BadRequestError):
        validate_create_payload(payload)


def test_validate_create_payload_invalid_port_range() -> None:
    payload = {"frontend_branch": "x", "backend_branch": "y", "port": 70000}
    with pytest.raises(BadRequestError):
        validate_create_payload(payload)


def test_validate_create_payload_invalid_port_type() -> None:
    payload = {"frontend_branch": "x", "backend_branch": "y", "port": "bad"}
    with pytest.raises(BadRequestError):
        validate_create_payload(payload)


def test_parse_request_rejects_sql_dump_json() -> None:
    app = Flask(__name__)
    with app.test_request_context(
        "/sandbox",
        method="POST",
        json={
            "frontend_branch": "main",
            "backend_branch": "main",
            "port": 4000,
            "sql_dump": "x",
        },
    ):
        with pytest.raises(UnprocessableError):
            parse_create_request(request)


def test_parse_request_rejects_sql_dump_multipart() -> None:
    app = Flask(__name__)
    with app.test_request_context(
        "/sandbox",
        method="POST",
        data={
            "frontend_branch": "main",
            "backend_branch": "main",
            "port": "4000",
            "sql_dump": (io.BytesIO(b"sample"), "dump.sql"),
        },
    ):
        with pytest.raises(UnprocessableError):
            parse_create_request(request)
