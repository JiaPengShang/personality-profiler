# Personality Profiler

A small web application that turns a 20-question personality questionnaire into a written profile. It is built with **FastAPI**, vanilla **HTML/CSS/JavaScript** and **Docker**.

Each submission produces:

* Big Five trait scores
* A career-fit assessment
* A movie recommendation from the OMDb API
* Random pictures of the visitor's favourite pets

## Features

* **Single-page front end**: the landing page fetches the questionnaire fragment and renders results without page reloads.
* **Server-side validation** with Pydantic models: bounded text fields, a 1–5 range for every answer, enumerated choices and birth-year checks.
* **Big Five scoring**: the 20 answers map to extraversion, conscientiousness, openness, agreeableness and emotional stability, with negatively worded items reverse-scored.
* **Career fit**: each job choice is matched against the traits most relevant to it and given a suitability score and verdict.
* **External APIs**: a movie recommendation from the OMDb API, and pet images from the dog.ceo, TheCatAPI and random-d.uk APIs. The images are downloaded and stored on the server.
* **HTTP Basic authentication** on every route, including the stored images.
* **JSON persistence**: the last submission and the generated profile are saved as JSON and exposed at `/view/input` and `/view/profile`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_USERNAME` | `demo` | Basic-auth username |
| `APP_PASSWORD` | `demo` | Basic-auth password |
| `OMDB_API_KEY` | *(empty)* | [OMDb](https://www.omdbapi.com/apikey.aspx) key; without it the app still suggests a title but skips the live lookup |

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export APP_USERNAME=demo APP_PASSWORD=change-me OMDB_API_KEY=your_omdb_key
uvicorn main:app --reload
```

Open <http://127.0.0.1:8000> and sign in with the configured credentials.

## Run with Docker

```bash
docker build -t personality-profiler .
docker run --rm -p 8000:8000 \
  -e APP_USERNAME=demo -e APP_PASSWORD=change-me \
  -e OMDB_API_KEY=your_omdb_key \
  personality-profiler
```

## Routes

| Route | Description |
|---|---|
| `GET /` | Single-page application shell |
| `GET /form` | Questionnaire HTML fragment |
| `POST /submit` | Validate and store a submission |
| `POST /analyze` | Build the profile and fetch the movie and pet images |
| `GET /view/input` | Stored submission (JSON) |
| `GET /view/profile` | Generated profile (JSON) |
| `GET /images/{filename}` | Stored pet images (authenticated) |

## Project Structure

```
.
├─ main.py              # FastAPI app: models, scoring, external APIs, routes
├─ templates/
│  ├─ index.html        # SPA shell
│  └─ psycho.html       # questionnaire fragment
├─ static/
│  ├─ app.js            # front-end logic (fetch, render results)
│  └─ style.css
├─ requirements.txt
└─ Dockerfile
```
