import json
import os
import secrets
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

import requests
from fastapi import Depends, FastAPI, Form, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, conint, field_validator, model_validator

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
SAVED_IMAGES_DIR = BASE_DIR / "saved_images"
INPUT_FILE = BASE_DIR / "input_data.json"
PROFILE_FILE = BASE_DIR / "profile_data.json"

SAVED_IMAGES_DIR.mkdir(exist_ok=True)

security = HTTPBasic()

APP_USERNAME = os.getenv("APP_USERNAME", "demo")
APP_PASSWORD = os.getenv("APP_PASSWORD", "demo")
OMDB_API_KEY = os.getenv("OMDB_API_KEY", "")
CURRENT_YEAR = datetime.now().year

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

QuestionScore = conint(ge=1, le=5)
GenderChoice = Literal["M", "F", "X"]
JobChoice = Literal["ceo", "astronaut", "doctor", "model", "rockstar", "garbage"]
PetChoice = Literal["dog", "cat", "duck"]


# =========================
# Pydantic models
# =========================

class MessageResponse(BaseModel):
    message: str


class ProfileFormData(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    gender: GenderChoice
    birthyear: int = Field(..., ge=1900, le=CURRENT_YEAR)
    birthplace: str = Field(..., min_length=1, max_length=100)
    residence: str = Field(..., min_length=1, max_length=100)

    question1: QuestionScore
    question2: QuestionScore
    question3: QuestionScore
    question4: QuestionScore
    question5: QuestionScore
    question6: QuestionScore
    question7: QuestionScore
    question8: QuestionScore
    question9: QuestionScore
    question10: QuestionScore
    question11: QuestionScore
    question12: QuestionScore
    question13: QuestionScore
    question14: QuestionScore
    question15: QuestionScore
    question16: QuestionScore
    question17: QuestionScore
    question18: QuestionScore
    question19: QuestionScore
    question20: QuestionScore

    job: JobChoice
    pets: list[PetChoice] = Field(default_factory=list)
    message: str = Field(default="", max_length=1000)

    @field_validator("name", "birthplace", "residence", "message", mode="before")
    @classmethod
    def strip_text_fields(cls, value):
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("name", "birthplace", "residence")
    @classmethod
    def require_non_empty_text(cls, value: str) -> str:
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @model_validator(mode="after")
    def normalize_lists(self):
        self.pets = list(dict.fromkeys(self.pets))
        return self

    def question_scores(self) -> dict[str, int]:
        return {
            f"question{number}": getattr(self, f"question{number}")
            for number in range(1, 21)
        }


class InputViewModel(BaseModel):
    name: str
    gender: GenderChoice
    birthyear: int
    age_estimate: int
    birthplace: str
    residence: str
    job: JobChoice
    job_label: str
    pets: list[PetChoice]
    message: str
    question_scores: dict[str, int]
    question_prompts: dict[str, str]
    submitted_at: str


class TraitInsight(BaseModel):
    trait: str
    label: str
    score: float
    level: str
    insight: str


class CareerAssessment(BaseModel):
    job: JobChoice
    job_label: str
    score: float
    verdict: str
    summary: str


class MovieRecommendation(BaseModel):
    title: str
    year: str
    genre: str
    plot: str
    poster: str = ""


class PetImage(BaseModel):
    pet: PetChoice
    label: str
    filename: str
    image_path: str


class ProfileViewModel(BaseModel):
    name: str
    generated_at: str
    profile_summary: str
    career_assessment: CareerAssessment
    trait_scores: dict[str, float]
    trait_insights: list[TraitInsight]
    recommended_movie: MovieRecommendation
    pet_images: list[PetImage]
    message_analysis: str


# =========================
# Auth / utilities
# =========================

def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    correct_username = secrets.compare_digest(credentials.username.encode(), APP_USERNAME.encode())
    correct_password = secrets.compare_digest(credentials.password.encode(), APP_PASSWORD.encode())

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


def serve_protected_file(path: Path, not_found_detail: str, media_type: str | None = None):
    if not path.exists():
        raise HTTPException(status_code=404, detail=not_found_detail)
    return FileResponse(path, media_type=media_type)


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


# =========================
# Analysis helpers
# =========================

def build_trait_scores(data: InputViewModel) -> dict[str, float]:
    q = data.question_scores
    traits = {
        "extraversion": [
            q["question1"],
            q["question8"],
            reverse_score(q["question14"]),
            reverse_score(q["question16"]),
        ],
        "conscientiousness": [
            q["question2"],
            q["question10"],
            reverse_score(q["question5"]),
            reverse_score(q["question12"]),
            reverse_score(q["question15"]),
        ],
        "openness": [
            q["question3"],
            q["question7"],
            q["question11"],
        ],
        "agreeableness": [
            q["question4"],
            reverse_score(q["question9"]),
            reverse_score(q["question17"]),
            reverse_score(q["question18"]),
            q["question20"],
        ],
        "emotional_stability": [
            q["question6"],
            reverse_score(q["question13"]),
            reverse_score(q["question19"]),
        ],
    }
    return {trait: round(sum(values) / len(values), 2) for trait, values in traits.items()}


def build_trait_insights(trait_scores: dict[str, float]) -> list[TraitInsight]:
    insights: list[TraitInsight] = []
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
            TraitInsight(
                trait=trait,
                label=TRAIT_LABELS[trait],
                score=score,
                level=score_to_level(score),
                insight=descriptions[trait][band],
            )
        )
    return insights


def build_profile_summary(data: InputViewModel, trait_scores: dict[str, float]) -> str:
    strongest_trait = max(trait_scores, key=trait_scores.get)
    weakest_trait = min(trait_scores, key=trait_scores.get)

    travel_note = (
        "Having lived in more than one country may have strengthened your adaptability."
        if data.birthplace.strip().lower() != data.residence.strip().lower()
        else "Your profile suggests consistency between your background and current environment."
    )

    pet_note = (
        f"Your choice of pets ({', '.join(PET_LABELS[pet] for pet in data.pets)}) hints at the kind of companionship you value."
        if data.pets
        else "Choosing no pets suggests independence and a focus on human-centred priorities."
    )

    return (
        f"{data.name} is approximately {data.age_estimate} years old and shows the strongest tendency toward "
        f"{TRAIT_LABELS[strongest_trait].lower()} while {TRAIT_LABELS[weakest_trait].lower()} is the least dominant area. "
        f"{travel_note} {pet_note}"
    )


def build_career_assessment(data: InputViewModel, trait_scores: dict[str, float]) -> CareerAssessment:
    relevant_traits = JOB_TRAIT_WEIGHTS[data.job]
    suitability_score = round(
        sum(trait_scores[trait] for trait in relevant_traits) / len(relevant_traits) * 20,
        1,
    )

    if suitability_score >= 85:
        verdict = "Excellent fit"
    elif suitability_score >= 72:
        verdict = "Strong fit"
    elif suitability_score >= 58:
        verdict = "Promising fit"
    else:
        verdict = "Possible fit with development"

    message_parts = [
        f"For the role of {JOB_LABELS[data.job]}, your overall suitability score is {suitability_score}/100.",
        f"The best supporting traits are {', '.join(TRAIT_LABELS[trait].lower() for trait in relevant_traits)}.",
    ]

    if data.message.strip():
        message_parts.append(
            "Your personal comment suggests self-awareness, which improves the credibility of your profile."
        )

    return CareerAssessment(
        job=data.job,
        job_label=JOB_LABELS[data.job],
        score=suitability_score,
        verdict=verdict,
        summary=" ".join(message_parts),
    )


def choose_movie_title(data: InputViewModel, trait_scores: dict[str, float]) -> str:
    strongest_trait = max(trait_scores, key=trait_scores.get)
    if data.job in JOB_MOVIES:
        return JOB_MOVIES[data.job]
    return TRAIT_MOVIES.get(strongest_trait, "Forrest Gump")


def fetch_movie_from_omdb(title: str) -> MovieRecommendation:
    if not OMDB_API_KEY or OMDB_API_KEY == "YOUR_OMDB_KEY":
        return MovieRecommendation(
            title=title,
            year="N/A",
            genre="N/A",
            plot="Add a valid OMDb API key to enable live movie recommendations.",
            poster="",
        )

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

        return MovieRecommendation(
            title=data.get("Title", title),
            year=data.get("Year", "N/A"),
            genre=data.get("Genre", "N/A"),
            plot=data.get("Plot", "N/A"),
            poster=data.get("Poster", ""),
        )
    except Exception as exc:
        return MovieRecommendation(
            title=title,
            year="N/A",
            genre="N/A",
            plot=f"Movie lookup failed: {exc}",
            poster="",
        )


def fetch_pet_image_url(pet: PetChoice) -> str | None:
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


def download_image(url: str | None, pet: PetChoice) -> str | None:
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


# =========================
# Payload builders
# =========================

def build_input_payload(form_data: ProfileFormData) -> InputViewModel:
    return InputViewModel(
        name=form_data.name,
        gender=form_data.gender,
        birthyear=form_data.birthyear,
        age_estimate=compute_age(form_data.birthyear),
        birthplace=form_data.birthplace,
        residence=form_data.residence,
        job=form_data.job,
        job_label=JOB_LABELS[form_data.job],
        pets=form_data.pets,
        message=form_data.message,
        question_scores=form_data.question_scores(),
        question_prompts=QUESTION_TEXT,
        submitted_at=datetime.now().isoformat(timespec="seconds"),
    )


# =========================
# Routes
# =========================

@app.get("/", response_class=HTMLResponse)
def home(username: str = Depends(verify_credentials)) -> str:
    return (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/form", response_class=HTMLResponse)
def get_form(username: str = Depends(verify_credentials)) -> str:
    return (TEMPLATES_DIR / "psycho.html").read_text(encoding="utf-8")


@app.get("/style.css")
def get_stylesheet(username: str = Depends(verify_credentials)):
    return serve_protected_file(
        STATIC_DIR / "style.css",
        "Stylesheet not found",
        media_type="text/css",
    )


@app.get("/app.js")
def get_javascript(username: str = Depends(verify_credentials)):
    return serve_protected_file(
        STATIC_DIR / "app.js",
        "JavaScript file not found",
        media_type="application/javascript",
    )


@app.post("/submit", response_model=MessageResponse)
def submit_form(
    form_data: Annotated[ProfileFormData, Form()],
    username: str = Depends(verify_credentials),
):
    payload = build_input_payload(form_data)
    save_json(INPUT_FILE, payload.model_dump(mode="json"))

    return MessageResponse(
        message="Input data saved successfully. You can now run the profile analysis."
    )


@app.post("/analyze", response_model=MessageResponse)
def analyze(username: str = Depends(verify_credentials)):
    if not INPUT_FILE.exists():
        return JSONResponse(
            status_code=404,
            content={"message": "No input data found. Please submit the form before analysis."},
        )

    input_data = InputViewModel(**load_json(INPUT_FILE))

    trait_scores = build_trait_scores(input_data)
    trait_insights = build_trait_insights(trait_scores)
    career_assessment = build_career_assessment(input_data, trait_scores)
    recommended_movie = fetch_movie_from_omdb(choose_movie_title(input_data, trait_scores))

    pet_images: list[PetImage] = []
    for pet in input_data.pets:
        image_url = fetch_pet_image_url(pet)
        filename = download_image(image_url, pet)
        if filename:
            pet_images.append(
                PetImage(
                    pet=pet,
                    label=PET_LABELS[pet],
                    filename=filename,
                    image_path=f"/images/{filename}",
                )
            )

    message_analysis = (
        "Your comment was included as part of the personal context for this playful profile."
        if input_data.message.strip()
        else "No extra comment was supplied, so the profile is based entirely on the structured answers."
    )

    profile_data = ProfileViewModel(
        name=input_data.name,
        generated_at=datetime.now().isoformat(timespec="seconds"),
        profile_summary=build_profile_summary(input_data, trait_scores),
        career_assessment=career_assessment,
        trait_scores=trait_scores,
        trait_insights=trait_insights,
        recommended_movie=recommended_movie,
        pet_images=pet_images,
        message_analysis=message_analysis,
    )

    save_json(PROFILE_FILE, profile_data.model_dump(mode="json"))

    return MessageResponse(
        message="Psychological profile generated successfully. Open View Profile to inspect the result."
    )


@app.get("/view/input", response_model=InputViewModel)
def view_input(username: str = Depends(verify_credentials)):
    if not INPUT_FILE.exists():
        return JSONResponse(status_code=404, content={"message": "No input data found yet."})
    return InputViewModel(**load_json(INPUT_FILE))


@app.get("/view/profile", response_model=ProfileViewModel)
def view_profile(username: str = Depends(verify_credentials)):
    if not PROFILE_FILE.exists():
        return JSONResponse(
            status_code=404,
            content={"message": "No profile data found yet. Please run the analysis first."},
        )
    return ProfileViewModel(**load_json(PROFILE_FILE))


@app.get("/images/{filename}")
def get_image(filename: str, username: str = Depends(verify_credentials)):
    return serve_protected_file(SAVED_IMAGES_DIR / filename, "Image not found")