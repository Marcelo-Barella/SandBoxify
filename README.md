# Sandboxify

Sandboxify is a Flask orchestrator that provisions disposable Docker sandboxes from two branch inputs:

- Frontend: `https://github.com/Sigasoft-CRM/app.git`
- Backend: `https://github.com/Sigasoft-CRM/api-sigasoft.git`

Each sandbox gets:

- Fresh clone of both repositories
- Isolated Docker network
- Internal-only backend container
- Frontend container exposed on requested host port
- Runtime backend database environment overrides

SQL dump import is intentionally disabled and returns `422`.

## Assumptions used

- Backend runs with `php artisan serve --host=0.0.0.0 --port=8000`.
- Backend image uses `php:8.2-cli`.
- Frontend image uses `node:20-alpine`.
- Frontend runtime script auto-selects one of `dev`, `start`, or `preview` from `package.json`.
- Sandboxify state is in-memory.

## Endpoints

- `POST /sandbox`
- `GET /sandboxes`
- `GET /sandbox/<id>`
- `DELETE /sandbox/<id>`

### Create sandbox request

`POST /sandbox` with JSON:

```json
{
  "frontend_branch": "feature/new-dashboard",
  "backend_branch": "feature/api-v2",
  "port": 4000
}
```

Response:

```json
{
  "id": "sbx-a1b2c3",
  "status": "running",
  "port": 4000,
  "url": "http://localhost:4000",
  "containers": {
    "frontend": "sbx-a1b2c3-frontend",
    "backend": "sbx-a1b2c3-backend"
  },
  "frontend_branch": "feature/new-dashboard",
  "backend_branch": "feature/api-v2"
}
```

### SQL dump rejection

If `sql_dump` is provided in JSON or multipart data:

```json
{
  "error": "SQL dump import is not yet supported."
}
```

## Run

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start API:

```bash
python app.py
```

## Test

```bash
pytest tests/test_validation.py tests/test_api.py
```
