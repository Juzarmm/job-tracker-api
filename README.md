# Job Tracker API

A small REST API to track your job applications. Add an application, move it through the stages (applied, screening, interview, offer, rejected), and check your counts on one endpoint.

Built with FastAPI and SQLite. 28 tests run without a network or an account.

## Live demo

- API: https://job-tracker-api-qwmt.onrender.com/
- Interactive docs (try requests in the browser): https://job-tracker-api-qwmt.onrender.com/docs
- Counts: https://job-tracker-api-qwmt.onrender.com/stats

The demo starts with 3 sample applications. Anyone with the link can add, change, and delete this data. A free cron-job.org schedule and a scheduled job in the [profile repo](https://github.com/Juzarmm/Juzarmm/blob/main/.github/workflows/keep-awake.yml) ping this service every 10 minutes from about 08:00 to 15:00 UTC, so it is usually awake in that window. Outside that window the free Render service sleeps after 15 minutes without visits, and the first request can take up to a minute. The data also resets when the service restarts.

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/health` | Says the service is up |
| GET | `/applications` | Lists applications. Filters: `status`, `limit`, `offset` |
| POST | `/applications` | Adds an application. Returns 201 |
| GET | `/applications/{id}` | Returns one application, or 404 |
| PATCH | `/applications/{id}` | Changes only the fields you send |
| DELETE | `/applications/{id}` | Removes an application. Returns 204 |
| GET | `/stats` | Counts applications per status |

`/` lists the endpoints. `/docs` opens the interactive API docs, where you can send requests from the browser.

## Example

```text
$ curl -X POST http://localhost:8000/applications \
    -H "Content-Type: application/json" \
    -d '{"company": "Acme", "role": "Backend Engineer", "job_url": "https://acme.example/jobs/1"}'
{"id":1,"company":"Acme","role":"Backend Engineer","status":"applied","applied_on":"2026-12-15","job_url":"https://acme.example/jobs/1","notes":null,"created_at":"2026-12-15T08:37:31Z","updated_at":"2026-12-15T08:37:31Z"}

$ curl -X PATCH http://localhost:8000/applications/1 \
    -H "Content-Type: application/json" -d '{"status": "interview"}'
{"id":1,"company":"Acme","role":"Backend Engineer","status":"interview","applied_on":"2026-12-15","job_url":"https://acme.example/jobs/1","notes":null,"created_at":"2026-12-15T08:37:31Z","updated_at":"2026-12-15T08:37:32Z"}

$ curl http://localhost:8000/stats
{"total":1,"by_status":{"applied":0,"screening":0,"interview":1,"offer":0,"rejected":0}}

$ curl http://localhost:8000/applications/9
{"detail":"Application 9 not found"}
```

## Rules the API enforces

- `company` and `role` are required, 1 to 100 characters after extra spaces are removed.
- `status` must be one of: applied, screening, interview, offer, rejected. Default: applied.
- `applied_on` is a date (YYYY-MM-DD). Default: today. A future date is rejected.
- `job_url` is optional and must start with http:// or https://.
- `notes` is optional, up to 2000 characters.
- Unknown fields are rejected with 422, so typos do not go unnoticed.
- PATCH changes only the fields you send. An empty PATCH or null for a required field is rejected.

## Quick start

```bash
git clone https://github.com/Juzarmm/job-tracker-api.git
cd job-tracker-api
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://localhost:8000/docs for the interactive docs, or http://localhost:8000/ for the endpoint list.

Data is stored in `jobs.db` (SQLite). Set `JOBS_DB` to use another file.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

28 tests cover every endpoint, the validation rules, pagination, 404 cases, and data that survives a restart. GitHub Actions runs them on every push.

## Design notes

- `create_app(db_path)` builds the app with its own database. Tests pass a temporary file, so they never touch real data.
- Pydantic models validate input before the database sees it.
- Every database call opens and closes its own SQLite connection, and uses SQL parameters, never string-built queries with user values.
- Bad input returns 422, unknown ids return 404, create returns 201, delete returns 204.

## Deploy on Render

Render runs this repo as a Python web service:

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Plan: free

## Limits

- No login. Anyone with the link can read and write the data.
- SQLite is right for one small server. On a free host, the file resets when the service restarts.
- No rate limit yet.

## Project layout

```text
job-tracker-api/
├── app/
│   ├── main.py      # FastAPI app and routes
│   ├── models.py    # request and response models (validation)
│   └── db.py        # SQLite storage
├── tests/
│   ├── test_api.py  # endpoint and validation tests
│   └── test_db.py   # storage tests
├── requirements.txt
├── requirements-dev.txt
└── .github/workflows/tests.yml
```

## License

MIT. See [LICENSE](LICENSE).
