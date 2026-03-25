# Assignment 1 - Online Psychological Profiling

This project implements the `159.352` Assignment 1 brief using `FastAPI`, vanilla `HTML/CSS/JavaScript`, and Docker.

## Features

- HTTP Basic Authentication protecting all assignment routes and resources
- Single-page front end that dynamically fetches `psycho.html`
- Server-side form storage in JSON format
- Server-side psychological profile analysis
- OMDb movie recommendation fetched via REST API
- Random pet image download from dog, cat, and duck APIs
- Dockerized deployment

## Credentials

Set your own 8-digit student ID before submission. The assignment requires the same value for both username and password.

```bash
export STUDENT_ID=23010093
export OMDB_API_KEY=your_omdb_api_key
```

## Run Locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and log in with your student ID for both username and password.

## Build and Run with Docker

```bash
docker build -t assignment1-profile .
docker run --rm -p 8000:8000 \
  -e STUDENT_ID=23010093 \
  -e OMDB_API_KEY=your_omdb_api_key \
  assignment1-profile
```

## Assignment Routes

- `/` - landing page SPA
- `/form` - HTML form fragment
- `/submit` - save form data on the server
- `/analyze` - generate profile data and pet images
- `/view/input` - serialized saved input data
- `/view/profile` - serialized generated profile
- `/images/{filename}` - protected image delivery
