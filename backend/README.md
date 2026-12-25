# Backend

The FastAPI application is in `app/`; automated tests are in `tests/`.
The server also serves the static frontend from the sibling `frontend/` directory.

## Run

Install the Python dependencies using the instructions in the repository
[README](../README.md). From the repository root, start the server with:

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The account database defaults to `%USERPROFILE%\.math-tutor\math_tutor.sqlite3`.
Set `MATH_TUTOR_DATA_DIR` to use another data directory. On first startup, the
app downloads its question dataset. Diagram rendering requires Asymptote; set
`ASYMPTOTE_PATH` if it is not available on `PATH` or in the default Windows
install location. Model feedback requires Ollama with `gemma4:e2b` available.

## Tests

Run the tests separately from the repository root (the server does not need to
be running):

```powershell
python -m unittest discover -s backend\tests -t backend -v
```
