import json
import os
import secrets
import uuid
from datetime import datetime
from pathlib import Path

import requests
from fastapi import Depends, FastAPI, Form, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
SAVED_IMAGES_DIR = BASE_DIR / "saved_images"
INPUT_FILE = BASE_DIR / "input_data.json"
PROFILE_FILE = BASE_DIR / "profile_data.json"

SAVED_IMAGES_DIR.mkdir(exist_ok=True)

security = HTTPBasic()

STUDENT_ID = os.getenv("STUDENT_ID", "23010093")
OMDB_API_KEY = os.getenv("OMDB_API_KEY", "cd16448c")

QUESTION_TEXT = {
    "question1": "is talkative",
    "question2": "does a thorough job",
    "question3": "is original and comes up with new ideas",
    "question4": "is helpful and unselfish with others",
    "question5": "can be somewhat careless",
    "question6": "is relaxed and handles stress well",
    "question7": "is curious about many things",
    "question8": "is full of energy",
    "question9": "starts quarrels with others",
    "question10": "is a reliable worker",
    "question11": "is a deep thinker",
    "question12": "tends to be disorganized",
    "question13": "worries a lot",
    "question14": "tends to be quiet",
    "question15": "tends to be lazy",
    "question16": "is sometimes shy",
    "question17": "is sometimes rude to others",
    "question18": "tends to find fault with others",
    "question19": "gets nervous easily",
    "question20": "likes to work in a team",
}

TRAIT_LABELS = {
    "extraversion": "Extraversion",
    "conscientiousness": "Conscientiousness",
    "openness": "Openness",
    "agreeableness": "Agreeableness",
    "emotional_stability": "Emotional Stability",
}

JOB_LABELS = {
    "ceo": "CEO of a large corporation",
    "astronaut": "Astronaut",
    "doctor": "Medical doctor",
    "model": "Fashion model",
    "rockstar": "Rock star",
    "garbage": "Refuse collection operative",
}

PET_LABELS = {
    "dog": "Dog",
    "cat": "Cat",
    "duck": "Duck",
}

JOB_TRAIT_WEIGHTS = {
    "ceo": ("extraversion", "conscientiousness", "emotional_stability"),
    "astronaut": ("openness", "conscientiousness", "emotional_stability"),
    "doctor": ("agreeableness", "conscientiousness", "emotional_stability"),
    "model": ("extraversion", "emotional_stability", "openness"),
    "rockstar": ("openness", "extraversion", "emotional_stability"),
    "garbage": ("conscientiousness", "agreeableness", "emotional_stability"),
}

JOB_MOVIES = {
    "ceo": "The Social Network",
    "astronaut": "Interstellar",
    "doctor": "Patch Adams",
    "model": "The Devil Wears Prada",
    "rockstar": "School of Rock",
    "garbage": "Wall-E",
}

TRAIT_MOVIES = {
    "extraversion": "The Secret Life of Walter Mitty",
    "conscientiousness": "The Pursuit of Happyness",
    "openness": "Everything Everywhere All at Once",
    "agreeableness": "Paddington 2",
    "emotional_stability": "The Martian",
}


def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    correct_username = secrets.compare_digest(credentials.username, STUDENT_ID)
    correct_password = secrets.compare_digest(credentials.password, STUDENT_ID)

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def save_json(path: Path, data: dict) -> None:
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def reverse_score(value: int) -> int:
    return 6 - value


def compute_age(birthyear: int) -> int:
    return datetime.now().year - birthyear


def score_to_level(score: float) -> str:
    if score >= 4.2:
        return "very strong"
    if score >= 3.4:
        return "strong"
    if score >= 2.6:
        return "balanced"
    if score >= 1.8:
        return "developing"
    return "low"


def build_trait_scores(data: dict) -> dict:
    q = data["question_scores"]
    traits = {
        "extraversion": [q["question1"], q["question8"], reverse_score(q["question14"]), reverse_score(q["question16"])],
        "conscientiousness": [q["question2"], q["question10"], reverse_score(q["question5"]), reverse_score(q["question12"]), reverse_score(q["question15"])],
        "openness": [q["question3"], q["question7"], q["question11"]],
        "agreeableness": [q["question4"], reverse_score(q["question9"]), reverse_score(q["question17"]), reverse_score(q["question18"]), q["question20"]],
        "emotional_stability": [q["question6"], reverse_score(q["question13"]), reverse_score(q["question19"])],
    }
    return {trait: round(sum(values) / len(values), 2) for trait, values in traits.items()}


def build_trait_insights(trait_scores: dict) -> list[dict]:
    insights = []
    descriptions = {
        "extraversion": {
            "high": "You come across as socially confident, energetic, and comfortable taking the lead.",
            "low": "You seem more reserved and reflective, which can support focused and independent work.",
        },
        "conscientiousness": {
            "high": "You show discipline, follow-through, and a tendency to work carefully.",
            "low": "You may prefer flexibility over routine, so structure could improve your results.",
        },
        "openness": {
            "high": "You appear imaginative, curious, and ready to explore new ideas.",
            "low": "You seem practical and grounded, with a preference for familiar approaches.",
        },
        "agreeableness": {
            "high": "You present as cooperative, considerate, and team-friendly.",
            "low": "You may be more blunt and independent, which can help in tough decisions but may create friction.",
        },
        "emotional_stability": {
            "high": "You appear calm under pressure and able to recover from setbacks.",
            "low": "You may feel pressure strongly, so support systems and preparation matter more for you.",
        },
    }

    for trait, score in trait_scores.items():
        band = "high" if score >= 3.5 else "low"
        insights.append(
            {
                "trait": trait,
                "label": TRAIT_LABELS[trait],
                "score": score,
                "level": score_to_level(score),
                "insight": descriptions[trait][band],
            }
        )
    return insights


def build_profile_summary(data: dict, trait_scores: dict) -> str:
    strongest_trait = max(trait_scores, key=trait_scores.get)
    weakest_trait = min(trait_scores, key=trait_scores.get)
    age = compute_age(data["birthyear"])
    travel_note = (
        "Having lived in more than one country may have strengthened your adaptability."
        if data["birthplace"].strip().lower() != data["residence"].strip().lower()
        else "Your profile suggests consistency between your background and current environment."
    )
    pets = data["pets"]
    pet_note = (
        f"Your choice of pets ({', '.join(PET_LABELS[pet] for pet in pets)}) hints at the kind of companionship you value."
        if pets
        else "Choosing no pets suggests independence and a focus on human-centred priorities."
    )
    return (
        f"{data['name']} is approximately {age} years old and shows the strongest tendency toward "
        f"{TRAIT_LABELS[strongest_trait].lower()} while {TRAIT_LABELS[weakest_trait].lower()} is the least dominant area. "
        f"{travel_note} {pet_note}"
    )


def build_career_assessment(data: dict, trait_scores: dict) -> dict:
    job = data["job"]
    relevant_traits = JOB_TRAIT_WEIGHTS[job]
    suitability_score = round(sum(trait_scores[trait] for trait in relevant_traits) / len(relevant_traits) * 20, 1)

    if suitability_score >= 85:
        verdict = "Excellent fit"
    elif suitability_score >= 72:
        verdict = "Strong fit"
    elif suitability_score >= 58:
        verdict = "Promising fit"
    else:
        verdict = "Possible fit with development"

    message_parts = [
        f"For the role of {JOB_LABELS[job]}, your overall suitability score is {suitability_score}/100.",
        f"The best supporting traits are {', '.join(TRAIT_LABELS[trait].lower() for trait in relevant_traits)}.",
    ]

    if data["message"].strip():
        message_parts.append("Your personal comment suggests self-awareness, which improves the credibility of your profile.")

    return {
        "job": job,
        "job_label": JOB_LABELS[job],
        "score": suitability_score,
        "verdict": verdict,
        "summary": " ".join(message_parts),
    }


def choose_movie_title(data: dict, trait_scores: dict) -> str:
    strongest_trait = max(trait_scores, key=trait_scores.get)
    if data["job"] in JOB_MOVIES:
        return JOB_MOVIES[data["job"]]
    return TRAIT_MOVIES.get(strongest_trait, "Forrest Gump")


def fetch_movie_from_omdb(title: str) -> dict:
    if not OMDB_API_KEY or OMDB_API_KEY == "YOUR_OMDB_KEY":
        return {
            "title": title,
            "year": "N/A",
            "genre": "N/A",
            "plot": "Add a valid OMDb API key to enable live movie recommendations.",
            "poster": "",
        }

    try:
        response = requests.get(
            "http://www.omdbapi.com/",
            params={"apikey": OMDB_API_KEY, "t": title},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("Response") == "False":
            raise ValueError(data.get("Error", "Movie not found"))
        return {
            "title": data.get("Title", title),
            "year": data.get("Year", "N/A"),
            "genre": data.get("Genre", "N/A"),
            "plot": data.get("Plot", "N/A"),
            "poster": data.get("Poster", ""),
        }
    except Exception as exc:
        return {
            "title": title,
            "year": "N/A",
            "genre": "N/A",
            "plot": f"Movie lookup failed: {exc}",
            "poster": "",
        }


def fetch_pet_image_url(pet: str) -> str | None:
    try:
        if pet == "dog":
            response = requests.get("https://dog.ceo/api/breeds/image/random", timeout=10)
            response.raise_for_status()
            return response.json().get("message")
        if pet == "cat":
            response = requests.get("https://api.thecatapi.com/v1/images/search", timeout=10)
            response.raise_for_status()
            data = response.json()
            if data and isinstance(data, list):
                return data[0].get("url")
        if pet == "duck":
            response = requests.get("https://random-d.uk/api/v2/random", timeout=10)
            response.raise_for_status()
            return response.json().get("url")
    except Exception:
        return None
    return None


def download_image(url: str | None, pet: str) -> str | None:
    if not url:
        return None

    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        extension = ".jpg"
        lower_url = url.lower()
        if ".png" in lower_url:
            extension = ".png"
        elif ".webp" in lower_url:
            extension = ".webp"
        elif ".jpeg" in lower_url:
            extension = ".jpeg"
        elif ".gif" in lower_url:
            extension = ".gif"

        filename = f"{pet}_{uuid.uuid4().hex[:8]}{extension}"
        filepath = SAVED_IMAGES_DIR / filename
        with filepath.open("wb") as file:
            file.write(response.content)
        return filename
    except Exception:
        return None


def validate_birthyear(birthyear: int) -> None:
    current_year = datetime.now().year
    if birthyear < 1900 or birthyear > current_year:
        raise HTTPException(status_code=422, detail="Birth year must be between 1900 and the current year.")


def build_input_payload(
    name: str,
    gender: str,
    birthyear: int,
    birthplace: str,
    residence: str,
    job: str,
    pets: list[str],
    message: str,
    questions: dict,
) -> dict:
    validate_birthyear(birthyear)

    return {
        "name": name.strip(),
        "gender": gender,
        "birthyear": birthyear,
        "age_estimate": compute_age(birthyear),
        "birthplace": birthplace.strip(),
        "residence": residence.strip(),
        "job": job,
        "job_label": JOB_LABELS[job],
        "pets": [pet for pet in pets if pet in PET_LABELS],
        "message": message.strip(),
        "question_scores": questions,
        "question_prompts": QUESTION_TEXT,
        "submitted_at": datetime.now().isoformat(timespec="seconds"),
    }


@app.get("/", response_class=HTMLResponse)
def home(username: str = Depends(verify_credentials)) -> str:
    return (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/form", response_class=HTMLResponse)
def get_form(username: str = Depends(verify_credentials)) -> str:
    return (TEMPLATES_DIR / "psycho.html").read_text(encoding="utf-8")


@app.post("/submit")
def submit_form(
    name: str = Form(...),
    gender: str = Form(...),
    birthyear: int = Form(...),
    birthplace: str = Form(...),
    residence: str = Form(...),
    question1: int = Form(...),
    question2: int = Form(...),
    question3: int = Form(...),
    question4: int = Form(...),
    question5: int = Form(...),
    question6: int = Form(...),
    question7: int = Form(...),
    question8: int = Form(...),
    question9: int = Form(...),
    question10: int = Form(...),
    question11: int = Form(...),
    question12: int = Form(...),
    question13: int = Form(...),
    question14: int = Form(...),
    question15: int = Form(...),
    question16: int = Form(...),
    question17: int = Form(...),
    question18: int = Form(...),
    question19: int = Form(...),
    question20: int = Form(...),
    job: str = Form(...),
    pets: list[str] = Form([]),
    message: str = Form(""),
    username: str = Depends(verify_credentials),
):
    question_scores = {
        "question1": question1,
        "question2": question2,
        "question3": question3,
        "question4": question4,
        "question5": question5,
        "question6": question6,
        "question7": question7,
        "question8": question8,
        "question9": question9,
        "question10": question10,
        "question11": question11,
        "question12": question12,
        "question13": question13,
        "question14": question14,
        "question15": question15,
        "question16": question16,
        "question17": question17,
        "question18": question18,
        "question19": question19,
        "question20": question20,
    }

    for question_name, score in question_scores.items():
        if score not in {1, 2, 3, 4, 5}:
            raise HTTPException(status_code=422, detail=f"{question_name} must be rated between 1 and 5.")

    if job not in JOB_LABELS:
        raise HTTPException(status_code=422, detail="Invalid job selection.")

    payload = build_input_payload(
        name=name,
        gender=gender,
        birthyear=birthyear,
        birthplace=birthplace,
        residence=residence,
        job=job,
        pets=pets,
        message=message,
        questions=question_scores,
    )
    save_json(INPUT_FILE, payload)
    return {"message": "Input data saved successfully. You can now run the profile analysis."}


@app.post("/analyze")
def analyze(username: str = Depends(verify_credentials)):
    if not INPUT_FILE.exists():
        return JSONResponse(
            status_code=404,
            content={"message": "No input data found. Please submit the form before analysis."},
        )

    input_data = load_json(INPUT_FILE)
    trait_scores = build_trait_scores(input_data)
    trait_insights = build_trait_insights(trait_scores)
    career_assessment = build_career_assessment(input_data, trait_scores)
    recommended_movie = fetch_movie_from_omdb(choose_movie_title(input_data, trait_scores))

    pet_images = []
    for pet in input_data.get("pets", []):
        image_url = fetch_pet_image_url(pet)
        filename = download_image(image_url, pet)
        if filename:
            pet_images.append(
                {
                    "pet": pet,
                    "label": PET_LABELS[pet],
                    "filename": filename,
                    "image_path": f"/images/{filename}",
                }
            )

    profile_data = {
        "name": input_data["name"],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "profile_summary": build_profile_summary(input_data, trait_scores),
        "career_assessment": career_assessment,
        "trait_scores": trait_scores,
        "trait_insights": trait_insights,
        "recommended_movie": recommended_movie,
        "pet_images": pet_images,
        "message_analysis": (
            "Your comment was included as part of the personal context for this playful profile."
            if input_data.get("message")
            else "No extra comment was supplied, so the profile is based entirely on the structured answers."
        ),
    }
    save_json(PROFILE_FILE, profile_data)
    return {"message": "Psychological profile generated successfully. Open View Profile to inspect the result."}


@app.get("/view/input")
def view_input(username: str = Depends(verify_credentials)):
    if not INPUT_FILE.exists():
        return JSONResponse(status_code=404, content={"message": "No input data found yet."})
    return load_json(INPUT_FILE)


@app.get("/view/profile")
def view_profile(username: str = Depends(verify_credentials)):
    if not PROFILE_FILE.exists():
        return JSONResponse(
            status_code=404,
            content={"message": "No profile data found yet. Please run the analysis first."},
        )
    return load_json(PROFILE_FILE)


@app.get("/images/{filename}")
def get_image(filename: str, username: str = Depends(verify_credentials)):
    filepath = SAVED_IMAGES_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(filepath)