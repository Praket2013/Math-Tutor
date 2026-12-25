# Math Tutor

Math Tutor is a FastAPI-backed web app for math practice, tests, saved progress,
and personalized feedback.

## Run locally

Run these commands from the repository root in PowerShell:

```powershell
python -m pip install -r .\backend\requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The app is served at `http://127.0.0.1:8000`. The VS Code task
**Start Math Tutor backend** starts the app with its working directory set to
`backend`. On its first start, the app downloads its question dataset. Model
feedback requires Ollama with `gemma4:e2b` available; diagram rendering requires
Asymptote installed.

## Project layout

- [backend/](backend/README.md) contains the API, math helpers, tests, and setup notes.
- [frontend/](frontend/README.md) contains pages, styles, scripts, and font assets.

## Credits

The MATH dataset was created by Dan Hendrycks, Collin Burns, Saurav Kadavath,
Akul Arora, Steven Basart, Eric Tang, Dawn Song, and Jacob Steinhardt. This
project uses the [`qwedsacf/competition_math` Hugging Face copy](https://huggingface.co/datasets/qwedsacf/competition_math).
See the [MATH dataset paper](https://arxiv.org/abs/2103.03874) and its
[original project](https://github.com/hendrycks/math).

Code for this project is credited to **Praket Ranjan**.
