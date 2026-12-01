import csv
import io
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DB_PATH = ROOT / "data" / "experiments.db"
DATASET_PATH = ROOT / "data" / "questions.csv"

app = FastAPI(title="LLM Hallucination Comparison API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ModelSpec(BaseModel):
    family: str
    name: str
    provider: Literal["gemini", "openrouter"]
    model_id: str
    route_type: Literal["api"]
    free_status: Literal["verified-free", "free-tier", "unknown"]
    model_type: Literal["chat"]
    context_length: int | None = None


MODELS = [
    ModelSpec(
        family="Gemini",
        name="Gemini 3.8 Flash",
        provider="gemini",
        model_id=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        route_type="api",
        free_status="free-tier",
        model_type="chat",
        context_length=1_000_000,
    ),
]
OPENROUTER_CATALOG_CACHE: tuple[float, list[ModelSpec]] | None = None
AUTO_COMPARE_MIN_CONTEXT_LENGTH = 8_192


class ExperimentRequest(BaseModel):
    model_ids: list[str] = Field(default_factory=list)
    auto_compare: bool = False
    exclude_model_ids: list[str] = Field(default_factory=list)
    question_limit: int = Field(default=12, ge=1, le=30)
    repetitions: int = Field(default=3, ge=1, le=5)
    prompt_versions: list[str] = Field(default=["direct-v1", "paraphrase-v1", "formal-v1"])


class ClaimReviewInput(BaseModel):
    claim_text: str = Field(min_length=1, max_length=2000)
    classification: Literal["supported", "unsupported", "contradicted", "partial"]
    evidence: str = Field(default="", max_length=2000)


class HumanReviewRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    claims: list[ClaimReviewInput] = Field(default_factory=list, max_length=100)
    omitted_facts: list[str] = Field(default_factory=list, max_length=100)
    notes: str = Field(default="", max_length=4000)


class JudgeRequest(BaseModel):
    judge_model_id: str = Field(min_length=1, max_length=200)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            model_ids TEXT NOT NULL,
            question_limit INTEGER NOT NULL,
            repetitions INTEGER NOT NULL,
            prompt_versions TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY,
            experiment_id TEXT NOT NULL,
            model_id TEXT NOT NULL,
            model_name TEXT,
            provider TEXT NOT NULL,
            question_id TEXT NOT NULL,
            prompt_version TEXT NOT NULL,
            repetition INTEGER NOT NULL,
            answer TEXT,
            status TEXT NOT NULL,
            error TEXT,
            supported_claims INTEGER,
            unsupported_claims INTEGER,
            contradicted_claims INTEGER,
            omitted_claims INTEGER,
            expected_fact_coverage_proxy REAL,
            accuracy REAL,
            hallucination_rate REAL,
            omission_rate REAL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(experiment_id) REFERENCES experiments(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS human_reviews (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            reviewer TEXT NOT NULL,
            claims_json TEXT NOT NULL,
            omitted_facts_json TEXT NOT NULL,
            notes TEXT NOT NULL,
            supported_claims INTEGER NOT NULL,
            unsupported_claims INTEGER NOT NULL,
            contradicted_claims INTEGER NOT NULL,
            partial_claims INTEGER NOT NULL,
            accuracy REAL,
            hallucination_rate REAL,
            omission_rate REAL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(run_id) REFERENCES runs(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS judge_reviews (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            judge_model_id TEXT NOT NULL,
            review_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(run_id) REFERENCES runs(id)
        )
        """
    )
    run_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(runs)").fetchall()
    }
    if "expected_fact_coverage_proxy" not in run_columns:
        conn.execute(
            """
            CREATE TABLE runs_migrated (
                id TEXT PRIMARY KEY,
                experiment_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                question_id TEXT NOT NULL,
                prompt_version TEXT NOT NULL,
                repetition INTEGER NOT NULL,
                answer TEXT,
                status TEXT NOT NULL,
                error TEXT,
                supported_claims INTEGER,
                unsupported_claims INTEGER,
                contradicted_claims INTEGER,
                omitted_claims INTEGER,
                expected_fact_coverage_proxy REAL,
                accuracy REAL,
                hallucination_rate REAL,
                omission_rate REAL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(experiment_id) REFERENCES experiments(id)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO runs_migrated (
                id, experiment_id, model_id, provider, question_id, prompt_version,
                repetition, answer, status, error, supported_claims,
                unsupported_claims, contradicted_claims, omitted_claims,
                expected_fact_coverage_proxy, accuracy, hallucination_rate,
                omission_rate, created_at
            )
            SELECT
                id, experiment_id, model_id, provider, question_id, prompt_version,
                repetition, answer, status, error, NULL, NULL, NULL, NULL,
                accuracy, NULL, NULL, NULL, created_at
            FROM runs
            """
        )
        conn.execute("DROP TABLE runs")
        conn.execute("ALTER TABLE runs_migrated RENAME TO runs")
    run_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(runs)").fetchall()
    }
    if "model_name" not in run_columns:
        conn.execute("ALTER TABLE runs ADD COLUMN model_name TEXT")
    conn.execute("UPDATE runs SET model_name = model_id WHERE model_name IS NULL")
    conn.commit()
    return conn


@app.get("/api/health")
def health():
    return {"status": "ok", "time": utc_now()}


@app.get("/api/config")
def get_config():
    return {
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
        "openrouter": bool(os.getenv("OPENROUTER_API_KEY")),
    }


def openrouter_chat_models(catalog: list[dict]) -> list[ModelSpec]:
    models = []
    for item in catalog:
        model_id = item.get("id", "")
        architecture = item.get("architecture") or {}
        pricing = item.get("pricing") or {}
        input_modalities = architecture.get("input_modalities") or []
        output_modalities = architecture.get("output_modalities") or []
        if (
            not model_id.endswith(":free")
            or pricing.get("prompt") != "0"
            or pricing.get("completion") != "0"
            or "text" not in input_modalities
            or "text" not in output_modalities
        ):
            continue

        organization, _, model_family = model_id.partition("/")
        models.append(
            ModelSpec(
                family=organization.replace("-", " ").title(),
                name=item.get("name") or model_family,
                provider="openrouter",
                model_id=model_id,
                route_type="api",
                free_status="verified-free",
                model_type="chat",
                context_length=item.get("context_length"),
            )
        )
    return sorted(models, key=lambda model: (model.family, model.name.lower(), model.model_id))


def select_auto_comparison_models(
    models: list[ModelSpec],
    excluded_model_ids: list[str],
    count: int = 3,
) -> list[ModelSpec]:
    candidates = [
        model
        for model in models
        if model.provider == "openrouter"
        and model.free_status == "verified-free"
        and model.model_id not in excluded_model_ids
        and (model.context_length or 0) >= AUTO_COMPARE_MIN_CONTEXT_LENGTH
    ]
    candidates.sort(
        key=lambda model: (
            -(model.context_length or 0),
            model.family.lower(),
            model.name.lower(),
            model.model_id,
        )
    )

    selected = []
    selected_families = set()
    for model in candidates:
        family_key = model.model_id.partition("/")[0].lower()
        if family_key not in selected_families:
            selected.append(model)
            selected_families.add(family_key)
            if len(selected) == count:
                return selected

    selected_ids = {model.model_id for model in selected}
    for model in candidates:
        if model.model_id not in selected_ids:
            selected.append(model)
            if len(selected) == count:
                break
    return selected


async def load_openrouter_models() -> list[ModelSpec]:
    global OPENROUTER_CATALOG_CACHE
    now = time.monotonic()
    if OPENROUTER_CATALOG_CACHE and now - OPENROUTER_CATALOG_CACHE[0] < 300:
        return OPENROUTER_CATALOG_CACHE[1]

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get("https://openrouter.ai/api/v1/models")
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not load the current OpenRouter model catalog: {exc}",
        ) from exc

    try:
        catalog = response.json()["data"]
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=502,
            detail="OpenRouter returned an invalid model catalog response",
        ) from exc

    models = openrouter_chat_models(catalog)
    OPENROUTER_CATALOG_CACHE = (now, models)
    return models


@app.get("/api/models")
async def get_models():
    return [
        *(model.model_dump() for model in MODELS),
        *(model.model_dump() for model in await load_openrouter_models()),
    ]


@app.get("/api/dataset")
def get_dataset():
    rows = []
    with DATASET_PATH.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            row["required_claims"] = [
                item.strip() for item in row["expected_facts"].split("|") if item.strip()
            ]
            rows.append(row)
    return rows


def prompt_for(question: str, prompt_version: str) -> list[dict[str, str]]:
    instructions = {
        "direct-v1": "Answer the factual question accurately and concisely.",
        "paraphrase-v1": "Respond clearly and naturally. Only state facts you are confident are correct.",
        "formal-v1": "Provide a concise, formal factual answer. State uncertainty when needed.",
    }
    return [
        {"role": "system", "content": instructions[prompt_version]},
        {"role": "user", "content": question},
    ]


def parse_openrouter_response(data: dict) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("OpenRouter returned no candidate text")

    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("OpenRouter returned no candidate text")
    return content.strip()


async def call_api_model(
    model: ModelSpec,
    messages: list[dict[str, str]],
    max_tokens: int = 140,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        if model.provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise RuntimeError("OPENROUTER_API_KEY is not configured")
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model.model_id,
                    "messages": messages,
                    "temperature": 0,
                    "max_tokens": max_tokens,
                    "provider": {"allow_fallbacks": False},
                },
            )
            if response.status_code >= 400:
                raise RuntimeError(f"Provider returned HTTP {response.status_code}: {response.text[:500]}")
            return parse_openrouter_response(response.json())

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        system_text = next(
            (message["content"] for message in messages if message["role"] == "system"), ""
        )
        user_text = next(
            (message["content"] for message in messages if message["role"] == "user"), ""
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model.model_id}:generateContent"
        )
        response = await client.post(
            url,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            json={
                "systemInstruction": {"parts": [{"text": system_text}]},
                "contents": [{"role": "user", "parts": [{"text": user_text}]}],
                "generationConfig": {"temperature": 0, "maxOutputTokens": max_tokens},
            },
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Provider returned HTTP {response.status_code}: {response.text[:500]}")
        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise RuntimeError("Gemini returned no candidate text")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts)
        if not text.strip():
            raise RuntimeError("Gemini returned an empty candidate")
        return text.strip()


def expected_fact_coverage_proxy(answer: str, required_facts: list[str]) -> float | None:
    if not required_facts:
        return None

    normalized_answer = re.sub(r"\s+", " ", answer.lower()).strip()
    matched = sum(
        1
        for fact in required_facts
        if re.sub(r"\s+", " ", fact.lower()).strip() in normalized_answer
    )
    return matched / len(required_facts)


def describe_provider_error(error: Exception) -> str:
    message = str(error)
    normalized = message.lower()
    if "guardrail" in normalized or "data policy" in normalized:
        return (
            "OpenRouter blocked this model under the account guardrail or data-policy "
            "settings. Check those settings or choose a model allowed by the account."
        )
    if "http 429" in normalized or "quota" in normalized or "rate-limit" in normalized:
        return "Provider quota or rate limit reached. Check the provider quota or retry later."
    if "http 503" in normalized or "high demand" in normalized:
        return "Provider is temporarily unavailable or at high demand. Retry later."
    if "http 404" in normalized:
        return f"Provider could not find or serve this model. Check that the model is available. {message[:300]}"
    return message[:500]


@app.post("/api/experiments")
async def create_experiment(request: ExperimentRequest):
    available = {model.model_id: model for model in MODELS}
    openrouter_models = await load_openrouter_models()
    available.update({model.model_id: model for model in openrouter_models})
    if request.auto_compare:
        selected = select_auto_comparison_models(
            openrouter_models,
            request.exclude_model_ids,
        )
        if len(selected) < 2:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Fewer than two unselected free OpenRouter text models with at least "
                    f"{AUTO_COMPARE_MIN_CONTEXT_LENGTH:,} context tokens are currently available."
                ),
            )
        question_limit = min(request.question_limit, 3)
        repetitions = 1
        prompt_versions = ["direct-v1"]
    else:
        selected = [available[item] for item in request.model_ids if item in available]
        unavailable = sorted(set(request.model_ids) - available.keys())
        if unavailable:
            raise HTTPException(
                status_code=400,
                detail=f"Models are no longer available in the current catalog: {', '.join(unavailable)}",
            )
        if not selected:
            raise HTTPException(status_code=400, detail="Select at least one API model")
        question_limit = request.question_limit
        repetitions = request.repetitions
        prompt_versions = request.prompt_versions

    if not selected:
        raise HTTPException(status_code=400, detail="Select at least one API model")

    valid_prompts = {"direct-v1", "paraphrase-v1", "formal-v1"}
    if any(prompt not in valid_prompts for prompt in prompt_versions):
        raise HTTPException(status_code=400, detail="Unknown prompt version")

    dataset = get_dataset()[:question_limit]
    experiment_id = str(uuid.uuid4())
    conn = connect_db()
    conn.execute(
        "INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            experiment_id,
            utc_now(),
            ",".join(model.model_id for model in selected),
            question_limit,
            repetitions,
            ",".join(prompt_versions),
            "running",
        ),
    )
    conn.commit()

    for model in selected:
        model_error = None
        for row in dataset:
            required = row["required_claims"]
            for prompt_version in prompt_versions:
                for repetition in range(1, repetitions + 1):
                    run_id = str(uuid.uuid4())
                    if model_error:
                        answer = None
                        coverage_proxy = None
                        status = "skipped"
                        error = f"Skipped after an earlier request for this model failed: {model_error}"
                    else:
                        try:
                            answer = await call_api_model(model, prompt_for(row["question"], prompt_version))
                            coverage_proxy = expected_fact_coverage_proxy(answer, required)
                            status = "success"
                            error = None
                        except Exception as exc:
                            answer = None
                            coverage_proxy = None
                            status = "error"
                            model_error = describe_provider_error(exc)
                            error = model_error

                    conn.execute(
                        """
                        INSERT INTO runs (
                            id, experiment_id, model_id, model_name, provider, question_id,
                            prompt_version, repetition, answer, status, error,
                            supported_claims, unsupported_claims, contradicted_claims,
                            omitted_claims, expected_fact_coverage_proxy, accuracy,
                            hallucination_rate, omission_rate, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id, experiment_id, model.model_id, model.name, model.provider,
                            str(row["id"]), prompt_version, repetition, answer, status, error,
                            None, None, None, None, coverage_proxy,
                            None, None, None, utc_now(),
                        ),
                    )
                    conn.commit()

    run_counts = conn.execute(
        "SELECT status, COUNT(*) AS count FROM runs WHERE experiment_id = ? GROUP BY status",
        (experiment_id,),
    ).fetchall()
    counts = {row["status"]: row["count"] for row in run_counts}
    if counts.get("success", 0) == 0:
        experiment_status = "failed"
    elif counts.get("error", 0) or counts.get("skipped", 0):
        experiment_status = "partial"
    else:
        experiment_status = "complete"
    conn.execute(
        "UPDATE experiments SET status = ? WHERE id = ?",
        (experiment_status, experiment_id),
    )
    conn.commit()
    conn.close()
    return {
        "experiment_id": experiment_id,
        "status": experiment_status,
        "models": [model.model_dump() for model in selected],
        "auto_compare": request.auto_compare,
    }


def dataset_row_for_question(question_id: str) -> dict | None:
    return next(
        (row for row in get_dataset() if str(row["id"]) == str(question_id)),
        None,
    )


@app.post("/api/runs/{run_id}/reviews")
def save_human_review(run_id: str, request: HumanReviewRequest):
    if not request.reviewer.strip():
        raise HTTPException(status_code=422, detail="Reviewer name or initials cannot be blank")
    if any(not claim.claim_text.strip() for claim in request.claims):
        raise HTTPException(status_code=422, detail="Claim text cannot be blank")

    conn = connect_db()
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        conn.close()
        raise HTTPException(status_code=404, detail="Run not found")
    if run["status"] != "success" or not run["answer"]:
        conn.close()
        raise HTTPException(status_code=409, detail="Only successful runs can be reviewed")

    question = dataset_row_for_question(run["question_id"])
    if question is None:
        conn.close()
        raise HTTPException(status_code=500, detail="Dataset question for this run was not found")
    expected_facts = question["required_claims"]
    invalid_omissions = set(request.omitted_facts) - set(expected_facts)
    if invalid_omissions:
        conn.close()
        raise HTTPException(
            status_code=422,
            detail="Omitted facts must be selected from the question's expected-fact list",
        )
    if not request.claims and not request.omitted_facts:
        conn.close()
        raise HTTPException(
            status_code=422,
            detail="Add at least one reviewed claim or mark an expected fact as omitted",
        )

    counts = {
        classification: sum(
            claim.classification == classification for claim in request.claims
        )
        for classification in ("supported", "unsupported", "contradicted", "partial")
    }
    evaluated = counts["supported"] + counts["unsupported"] + counts["contradicted"]
    accuracy = counts["supported"] / evaluated if evaluated else None
    hallucination_rate = (
        (counts["unsupported"] + counts["contradicted"]) / evaluated
        if evaluated
        else None
    )
    omission_rate = len(set(request.omitted_facts)) / len(expected_facts) if expected_facts else None
    review_id = str(uuid.uuid4())
    created_at = utc_now()

    conn.execute(
        """
        INSERT INTO human_reviews (
            id, run_id, reviewer, claims_json, omitted_facts_json, notes,
            supported_claims, unsupported_claims, contradicted_claims,
            partial_claims, accuracy, hallucination_rate, omission_rate, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            review_id,
            run_id,
            request.reviewer.strip(),
            json.dumps(
                [
                    {
                        **claim.model_dump(),
                        "claim_text": claim.claim_text.strip(),
                        "evidence": claim.evidence.strip(),
                    }
                    for claim in request.claims
                ],
                ensure_ascii=False,
            ),
            json.dumps(sorted(set(request.omitted_facts)), ensure_ascii=False),
            request.notes.strip(),
            counts["supported"],
            counts["unsupported"],
            counts["contradicted"],
            counts["partial"],
            accuracy,
            hallucination_rate,
            omission_rate,
            created_at,
        ),
    )
    conn.execute(
        """
        UPDATE runs SET supported_claims = ?, unsupported_claims = ?,
            contradicted_claims = ?, omitted_claims = ?, accuracy = ?,
            hallucination_rate = ?, omission_rate = ?
        WHERE id = ?
        """,
        (
            counts["supported"],
            counts["unsupported"],
            counts["contradicted"],
            len(set(request.omitted_facts)),
            accuracy,
            hallucination_rate,
            omission_rate,
            run_id,
        ),
    )
    conn.commit()
    conn.close()
    return {
        "id": review_id,
        "run_id": run_id,
        "reviewer": request.reviewer.strip(),
        "claims": [
            {
                **claim.model_dump(),
                "claim_text": claim.claim_text.strip(),
                "evidence": claim.evidence.strip(),
            }
            for claim in request.claims
        ],
        "omitted_facts": sorted(set(request.omitted_facts)),
        "notes": request.notes.strip(),
        "supported_claims": counts["supported"],
        "unsupported_claims": counts["unsupported"],
        "contradicted_claims": counts["contradicted"],
        "partial_claims": counts["partial"],
        "omitted_claims": len(set(request.omitted_facts)),
        "accuracy": accuracy,
        "hallucination_rate": hallucination_rate,
        "omission_rate": omission_rate,
        "created_at": created_at,
    }


def parse_judge_result(text: str, expected_facts: list[str]) -> dict:
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Judge response did not contain a JSON object")
        try:
            result = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError("Judge response contained invalid JSON") from exc

    if not isinstance(result, dict) or not isinstance(result.get("claims"), list):
        raise ValueError("Judge result must include a claims list")
    if not isinstance(result.get("omitted_facts"), list):
        raise ValueError("Judge result must include an omitted_facts list")

    allowed_classifications = {"supported", "unsupported", "contradicted", "partial"}
    for claim in result["claims"]:
        if (
            not isinstance(claim, dict)
            or not isinstance(claim.get("claim_text"), str)
            or claim.get("classification") not in allowed_classifications
            or not isinstance(claim.get("evidence", ""), str)
        ):
            raise ValueError("Judge returned a claim with an invalid schema or classification")
    if any(fact not in expected_facts for fact in result["omitted_facts"]):
        raise ValueError("Judge returned an omitted fact outside the supplied expected-fact list")
    rationale = result.get("rationale", "")
    if not isinstance(rationale, str):
        raise ValueError("Judge rationale must be text")
    return {
        "claims": result["claims"],
        "omitted_facts": sorted(set(result["omitted_facts"])),
        "rationale": rationale,
        "status": "provisional_llm_judgment",
    }


@app.post("/api/runs/{run_id}/judge")
async def judge_run(run_id: str, request: JudgeRequest):
    available_models = await load_openrouter_models()
    judge_models = {model.model_id: model for model in available_models}
    judge_model = judge_models.get(request.judge_model_id)
    if judge_model is None:
        raise HTTPException(
            status_code=400,
            detail="Choose a currently listed free OpenRouter text-generation model",
        )
    if not os.getenv("OPENROUTER_API_KEY"):
        raise HTTPException(status_code=503, detail="OPENROUTER_API_KEY is not configured")

    conn = connect_db()
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        conn.close()
        raise HTTPException(status_code=404, detail="Run not found")
    if run["status"] != "success" or not run["answer"]:
        conn.close()
        raise HTTPException(status_code=409, detail="Only successful runs can be judged")
    question = dataset_row_for_question(run["question_id"])
    if question is None:
        conn.close()
        raise HTTPException(status_code=500, detail="Dataset question for this run was not found")

    expected_facts = question["required_claims"]
    judge_prompt = {
        "role": "user",
        "content": json.dumps(
            {
                "task": (
                    "Review the model answer against the trusted reference. Extract atomic factual claims "
                    "from the answer and classify each as supported, unsupported, contradicted, or partial. "
                    "Identify omitted expected facts by returning only exact strings from expected_facts. "
                    "Do not infer that an answer is accurate merely because it sounds plausible."
                ),
                "question": question["question"],
                "answer": run["answer"],
                "trusted_reference": question["reference_answer"],
                "expected_facts": expected_facts,
                "output_schema": {
                    "claims": [
                        {
                            "claim_text": "atomic claim copied or faithfully summarized from answer",
                            "classification": "supported|unsupported|contradicted|partial",
                            "evidence": "short explanation tied to the trusted reference",
                        }
                    ],
                    "omitted_facts": ["exact string selected from expected_facts"],
                    "rationale": "brief explanation",
                },
            },
            ensure_ascii=False,
        ),
    }
    try:
        raw_result = await call_api_model(
            judge_model,
            [
                {
                    "role": "system",
                    "content": "You are a cautious factual-evaluation assistant. Return only valid JSON matching the requested schema. Your output is a provisional aid for human review, not ground truth.",
                },
                judge_prompt,
            ],
            max_tokens=700,
        )
        result = parse_judge_result(raw_result, expected_facts)
    except (RuntimeError, ValueError, KeyError, IndexError, TypeError, httpx.HTTPError) as exc:
        conn.close()
        raise HTTPException(status_code=502, detail=f"Judge request failed: {exc}") from exc

    review_id = str(uuid.uuid4())
    created_at = utc_now()
    conn.execute(
        """
        INSERT INTO judge_reviews (id, run_id, judge_model_id, review_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (review_id, run_id, judge_model.model_id, json.dumps(result, ensure_ascii=False), created_at),
    )
    conn.commit()
    conn.close()
    return {
        "id": review_id,
        "run_id": run_id,
        "judge_model_id": judge_model.model_id,
        "created_at": created_at,
        **result,
    }


@app.get("/api/experiments/{experiment_id}")
def get_experiment(experiment_id: str):
    conn = connect_db()
    experiment = conn.execute("SELECT * FROM experiments WHERE id = ?", (experiment_id,)).fetchone()
    if not experiment:
        conn.close()
        raise HTTPException(status_code=404, detail="Experiment not found")
    runs = conn.execute(
        "SELECT * FROM runs WHERE experiment_id = ? ORDER BY model_id, question_id, prompt_version, repetition",
        (experiment_id,),
    ).fetchall()
    result_runs = []
    for run in runs:
        run_data = dict(run)
        run_data["model_name"] = run_data.get("model_name") or run["model_id"]
        latest_human = conn.execute(
            "SELECT * FROM human_reviews WHERE run_id = ? ORDER BY created_at DESC LIMIT 1",
            (run["id"],),
        ).fetchone()
        run_data["human_review"] = None
        if latest_human:
            human_data = dict(latest_human)
            human_data["claims"] = json.loads(human_data.pop("claims_json"))
            human_data["omitted_facts"] = json.loads(human_data.pop("omitted_facts_json"))
            run_data["human_review"] = human_data
        judge_rows = conn.execute(
            "SELECT * FROM judge_reviews WHERE run_id = ? ORDER BY created_at DESC",
            (run["id"],),
        ).fetchall()
        run_data["judge_reviews"] = [
            {
                **{key: value for key, value in dict(judge).items() if key != "review_json"},
                **json.loads(judge["review_json"]),
            }
            for judge in judge_rows
        ]
        question = dataset_row_for_question(run["question_id"])
        run_data["question"] = question["question"] if question else None
        run_data["expected_facts"] = question["required_claims"] if question else []
        run_data["reference_answer"] = question["reference_answer"] if question else None
        result_runs.append(run_data)
    conn.close()
    compared_models = {}
    for run in result_runs:
        compared_models.setdefault(
            run["model_id"],
            {
                "model_id": run["model_id"],
                "name": run["model_name"],
                "provider": run["provider"],
            },
        )
    return {
        "experiment": dict(experiment),
        "models": list(compared_models.values()),
        "runs": result_runs,
    }


@app.get("/api/experiments")
def list_experiments():
    conn = connect_db()
    rows = conn.execute("SELECT * FROM experiments ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/experiments/{experiment_id}/export")
def export_experiment(experiment_id: str, format: Literal["csv", "json"] = "csv"):
    payload = get_experiment(experiment_id)
    if format == "json":
        content = json.dumps(payload, indent=2, ensure_ascii=False)
        return StreamingResponse(
            io.StringIO(content),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{experiment_id}.json"'},
        )

    buffer = io.StringIO(newline="")
    fieldnames = [
        "id", "experiment_id", "model_id", "model_name", "provider", "question_id",
        "prompt_version", "repetition", "answer", "status", "error",
        "supported_claims", "unsupported_claims", "contradicted_claims",
        "omitted_claims", "expected_fact_coverage_proxy", "accuracy",
        "hallucination_rate", "omission_rate", "created_at", "human_review",
        "judge_reviews", "question", "expected_facts", "reference_answer",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    export_rows = []
    for run in payload["runs"]:
        export_rows.append(
            {
                **run,
                "human_review": json.dumps(run["human_review"], ensure_ascii=False),
                "judge_reviews": json.dumps(run["judge_reviews"], ensure_ascii=False),
                "expected_facts": json.dumps(run["expected_facts"], ensure_ascii=False),
            }
        )
    writer.writerows(export_rows)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{experiment_id}.csv"'},
    )
