import asyncio
import csv
import json
import sqlite3
from pathlib import Path

import pytest
import httpx
from fastapi.testclient import TestClient

import backend.app as backend_api
from backend.app import (
    ModelSpec,
    app,
    expected_fact_coverage_proxy,
    openrouter_chat_models,
)


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openrouter_catalog_includes_only_free_text_generation_models():
    catalog = [
        {
            "id": "recursive/flint-v1.0:free",
            "name": "Recursive: Flint (free)",
            "context_length": 32768,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "pricing": {"prompt": "0", "completion": "0"},
        },
        {
            "id": "nvidia/nemotron-embed:free",
            "name": "Embedding model",
            "architecture": {"input_modalities": ["text"], "output_modalities": ["embeddings"]},
            "pricing": {"prompt": "0", "completion": "0"},
        },
        {
            "id": "provider/decision-model:free",
            "name": "Decision model",
            "architecture": {"input_modalities": ["text"], "output_modalities": ["decisions"]},
            "pricing": {"prompt": "0", "completion": "0"},
        },
        {
            "id": "provider/paid-chat",
            "name": "Paid chat model",
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "pricing": {"prompt": "0.000001", "completion": "0.000002"},
        },
    ]

    models = openrouter_chat_models(catalog)

    assert [model.model_id for model in models] == ["recursive/flint-v1.0:free"]
    assert models[0].provider == "openrouter"
    assert models[0].free_status == "verified-free"
    assert models[0].context_length == 32768


def test_auto_comparison_selects_distinct_free_models_with_sufficient_context():
    models = [
        ModelSpec(
            family=family,
            name=model_id,
            provider="openrouter",
            model_id=model_id,
            route_type="api",
            free_status="verified-free",
            model_type="chat",
            context_length=context_length,
        )
        for family, model_id, context_length in [
            ("Vendor A", "vendor-a/model-a:free", 65536),
            ("Vendor B", "vendor-b/model-b:free", 32768),
            ("Vendor C", "vendor-c/model-c:free", 16384),
            ("Vendor D", "vendor-d/model-d:free", 8192),
            ("Vendor E", "vendor-e/model-e:free", 4096),
        ]
    ]

    selected = backend_api.select_auto_comparison_models(
        models,
        excluded_model_ids=["vendor-a/model-a:free"],
    )

    assert [model.model_id for model in selected] == [
        "vendor-b/model-b:free",
        "vendor-c/model-c:free",
        "vendor-d/model-d:free",
    ]
    assert len({model.model_id.partition("/")[0] for model in selected}) == 3


def test_models_endpoint_combines_gemini_and_openrouter(monkeypatch):
    async def fake_openrouter_models():
        return openrouter_chat_models(
            [
                {
                    "id": "recursive/flint-v1.0:free",
                    "name": "Recursive: Flint (free)",
                    "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                    "pricing": {"prompt": "0", "completion": "0"},
                }
            ]
        )

    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_openrouter_models)

    response = client.get("/api/models")

    assert response.status_code == 200
    models = response.json()
    assert any(model["provider"] == "gemini" for model in models)
    assert any(model["model_id"] == "recursive/flint-v1.0:free" for model in models)


def test_dataset_has_unique_ids():
    dataset_path = Path(__file__).resolve().parent.parent / "data" / "questions.csv"
    with dataset_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    ids = [row["id"] for row in rows]
    assert len(rows) == 30
    assert len(ids) == len(set(ids))


def test_expected_fact_coverage_is_only_a_phrase_match_proxy():
    coverage = expected_fact_coverage_proxy(
        "Paris is the capital city of France.",
        ["Paris", "capital of France", "Eiffel Tower"],
    )

    assert coverage == 1 / 3
    assert expected_fact_coverage_proxy("Any answer", []) is None


def test_openrouter_empty_response_has_explicit_error():
    with pytest.raises(RuntimeError, match="OpenRouter returned no candidate text"):
        backend_api.parse_openrouter_response(
            {"choices": [{"message": {"content": None}}]}
        )


def test_experiment_stops_model_after_provider_policy_rejection(tmp_path, monkeypatch):
    database_path = tmp_path / "failed-experiment.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    model = ModelSpec(
        family="Recursive",
        name="Recursive Flint free",
        provider="openrouter",
        model_id="recursive/flint-v1.0:free",
        route_type="api",
        free_status="verified-free",
        model_type="chat",
    )
    calls = []

    async def fake_models():
        return [model]

    async def fake_call(model, messages, max_tokens=140):
        calls.append(model.model_id)
        raise RuntimeError("HTTP 404: model blocked by guardrail and data policy")

    monkeypatch.setattr(backend_api, "MODELS", [])
    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_models)
    monkeypatch.setattr(backend_api, "call_api_model", fake_call)

    response = client.post(
        "/api/experiments",
        json={
            "model_ids": [model.model_id],
            "question_limit": 1,
            "repetitions": 2,
            "prompt_versions": ["direct-v1", "formal-v1"],
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert calls == [model.model_id]
    experiment_id = response.json()["experiment_id"]
    detail = client.get(f"/api/experiments/{experiment_id}").json()
    assert [run["status"] for run in detail["runs"]].count("error") == 1
    assert [run["status"] for run in detail["runs"]].count("skipped") == 3
    assert all("guardrail" in run["error"].lower() for run in detail["runs"])


def test_experiment_is_partial_if_some_model_runs_succeed(tmp_path, monkeypatch):
    database_path = tmp_path / "partial-experiment.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    model = ModelSpec(
        family="Recursive",
        name="Recursive Flint free",
        provider="openrouter",
        model_id="recursive/flint-v1.0:free",
        route_type="api",
        free_status="verified-free",
        model_type="chat",
    )
    calls = 0

    async def fake_models():
        return [model]

    async def fake_call(model, messages, max_tokens=140):
        nonlocal calls
        calls += 1
        if calls == 1:
            return "A successful response."
        raise RuntimeError("HTTP 429: quota exceeded")

    monkeypatch.setattr(backend_api, "MODELS", [])
    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_models)
    monkeypatch.setattr(backend_api, "call_api_model", fake_call)

    response = client.post(
        "/api/experiments",
        json={
            "model_ids": [model.model_id],
            "question_limit": 1,
            "repetitions": 3,
            "prompt_versions": ["direct-v1"],
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "partial"
    assert calls == 2
    detail = client.get(f"/api/experiments/{response.json()['experiment_id']}").json()
    assert [run["status"] for run in detail["runs"]].count("success") == 1
    assert [run["status"] for run in detail["runs"]].count("error") == 1
    assert [run["status"] for run in detail["runs"]].count("skipped") == 1


def test_auto_comparison_runs_and_returns_selected_model_names(tmp_path, monkeypatch):
    database_path = tmp_path / "auto-comparison.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    models = [
        ModelSpec(
            family=f"Vendor {index}",
            name=f"Model {index}",
            provider="openrouter",
            model_id=f"vendor-{index}/model-{index}:free",
            route_type="api",
            free_status="verified-free",
            model_type="chat",
            context_length=32768 * index,
        )
        for index in range(1, 5)
    ]
    calls = []

    async def fake_models():
        return models

    async def fake_call(model, messages, max_tokens=140):
        calls.append(model.model_id)
        return "A successful response."

    monkeypatch.setattr(backend_api, "MODELS", [])
    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_models)
    monkeypatch.setattr(backend_api, "call_api_model", fake_call)

    response = client.post(
        "/api/experiments",
        json={
            "auto_compare": True,
            "exclude_model_ids": ["vendor-4/model-4:free"],
            "question_limit": 30,
            "repetitions": 5,
            "prompt_versions": ["direct-v1", "formal-v1"],
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "complete"
    assert result["auto_compare"] is True
    assert [model["name"] for model in result["models"]] == [
        "Model 3",
        "Model 2",
        "Model 1",
    ]
    assert len(calls) == 9

    detail = client.get(f"/api/experiments/{result['experiment_id']}").json()
    assert detail["experiment"]["question_limit"] == 3
    assert detail["experiment"]["repetitions"] == 1
    assert detail["experiment"]["prompt_versions"] == "direct-v1"
    assert {model["name"] for model in detail["models"]} == {"Model 1", "Model 2", "Model 3"}
    assert {run["model_name"] for run in detail["runs"]} == {"Model 1", "Model 2", "Model 3"}


def test_gemini_request_respects_max_output_tokens(monkeypatch):
    captured = {}
    real_async_client = httpx.AsyncClient

    async def handler(request):
        captured["payload"] = request.read()
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": "OK"}]}}
                ]
            },
        )

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            self.client = real_async_client(transport=httpx.MockTransport(handler))

        async def __aenter__(self):
            return self.client

        async def __aexit__(self, *args):
            await self.client.aclose()

    monkeypatch.setattr(backend_api.httpx, "AsyncClient", MockAsyncClient)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used-for-network")
    model = ModelSpec(
        family="Gemini",
        name="test",
        provider="gemini",
        model_id="gemini-test",
        route_type="api",
        free_status="free-tier",
        model_type="chat",
    )

    answer = asyncio.run(
        backend_api.call_api_model(
            model,
            [{"role": "user", "content": "Reply OK"}],
            max_tokens=12,
        )
    )

    assert answer == "OK"
    assert json.loads(captured["payload"])["generationConfig"]["maxOutputTokens"] == 12


def test_legacy_proxy_scores_are_migrated_out_of_validated_metrics(tmp_path, monkeypatch):
    database_path = tmp_path / "legacy.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)

    with sqlite3.connect(database_path) as conn:
        conn.execute(
            """
            CREATE TABLE runs (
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
                supported_claims INTEGER NOT NULL DEFAULT 0,
                unsupported_claims INTEGER NOT NULL DEFAULT 0,
                contradicted_claims INTEGER NOT NULL DEFAULT 0,
                omitted_claims INTEGER NOT NULL DEFAULT 0,
                accuracy REAL,
                hallucination_rate REAL,
                omission_rate REAL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO runs (
                id, experiment_id, model_id, provider, question_id, prompt_version,
                repetition, status, supported_claims, unsupported_claims,
                contradicted_claims, omitted_claims, accuracy, hallucination_rate,
                omission_rate, created_at
            ) VALUES ('run-1', 'exp-1', 'model-1', 'openrouter', '1', 'direct-v1',
                      1, 'success', 1, 0, 0, 1, 0.5, 0.0, 0.5, '2026-01-01T00:00:00Z')
            """
        )

    conn = backend_api.connect_db()
    row = conn.execute(
        """
        SELECT expected_fact_coverage_proxy, supported_claims, unsupported_claims,
               contradicted_claims, omitted_claims, accuracy, hallucination_rate,
               omission_rate, model_name
        FROM runs WHERE id = 'run-1'
        """
    ).fetchone()
    conn.close()

    assert row["expected_fact_coverage_proxy"] == 0.5
    assert row["supported_claims"] is None
    assert row["unsupported_claims"] is None
    assert row["contradicted_claims"] is None
    assert row["omitted_claims"] is None
    assert row["accuracy"] is None
    assert row["hallucination_rate"] is None
    assert row["omission_rate"] is None
    assert row["model_name"] == "model-1"


def insert_successful_run(database_path, run_id="run-review"):
    conn = backend_api.connect_db()
    conn.execute(
        "INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("exp-review", "2026-01-01T00:00:00Z", "model-1", 1, 1, "direct-v1", "complete"),
    )
    conn.execute(
        """
        INSERT INTO runs (
            id, experiment_id, model_id, provider, question_id, prompt_version,
            repetition, answer, status, error, expected_fact_coverage_proxy, created_at
        ) VALUES (?, 'exp-review', 'recursive/flint-v1.0:free', 'openrouter', '1',
                  'direct-v1', 1, 'Paris is the capital of France.', 'success', NULL,
                  0.5, '2026-01-01T00:00:00Z')
        """,
        (run_id,),
    )
    conn.commit()
    conn.close()
    return run_id


def test_human_review_saves_claim_labels_and_calculates_metrics(tmp_path, monkeypatch):
    database_path = tmp_path / "reviews.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    run_id = insert_successful_run(database_path)

    response = client.post(
        f"/api/runs/{run_id}/reviews",
        json={
            "reviewer": "reviewer-1",
            "claims": [
                {
                    "claim_text": "Paris is the capital of France.",
                    "classification": "supported",
                    "evidence": "Matches the supplied reference.",
                },
                {
                    "claim_text": "Lyon is the capital of France.",
                    "classification": "contradicted",
                    "evidence": "The reference says Paris.",
                },
                {
                    "claim_text": "France has 20 regions.",
                    "classification": "partial",
                    "evidence": "Not established in the reference.",
                },
            ],
            "omitted_facts": ["capital of france"],
            "notes": "Review note",
        },
    )

    assert response.status_code == 200
    review = response.json()
    assert review["accuracy"] == 0.5
    assert review["hallucination_rate"] == 0.5
    assert review["omission_rate"] == 0.5
    assert review["partial_claims"] == 1

    detail = client.get("/api/experiments/exp-review").json()
    saved_run = detail["runs"][0]
    assert saved_run["human_review"]["reviewer"] == "reviewer-1"
    assert saved_run["accuracy"] == 0.5


def test_human_review_rejects_omitted_facts_not_in_dataset(tmp_path, monkeypatch):
    database_path = tmp_path / "invalid-review.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    run_id = insert_successful_run(database_path)

    response = client.post(
        f"/api/runs/{run_id}/reviews",
        json={
            "reviewer": "reviewer-1",
            "claims": [{"claim_text": "Claim", "classification": "supported"}],
            "omitted_facts": ["not in reference"],
        },
    )

    assert response.status_code == 422


def test_llm_judge_is_persisted_separately_from_human_scores(tmp_path, monkeypatch):
    database_path = tmp_path / "judge.db"
    monkeypatch.setattr(backend_api, "DB_PATH", database_path)
    run_id = insert_successful_run(database_path)
    judge_model = ModelSpec(
        family="Recursive",
        name="Recursive Flint free",
        provider="openrouter",
        model_id="recursive/flint-v1.0:free",
        route_type="api",
        free_status="verified-free",
        model_type="chat",
    )

    async def fake_models():
        return [judge_model]

    async def fake_judge_call(model, messages, max_tokens=140):
        assert model.model_id == judge_model.model_id
        assert max_tokens == 700
        return (
            '{"claims":[{"claim_text":"Paris is the capital of France.",'
            '"classification":"supported","evidence":"Matches reference."}],'
            '"omitted_facts":[],"rationale":"Supported by reference."}'
        )

    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_models)
    monkeypatch.setattr(backend_api, "call_api_model", fake_judge_call)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-used-for-network")

    response = client.post(
        f"/api/runs/{run_id}/judge",
        json={"judge_model_id": judge_model.model_id},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "provisional_llm_judgment"
    detail = client.get("/api/experiments/exp-review").json()
    saved_run = detail["runs"][0]
    assert saved_run["judge_reviews"][0]["judge_model_id"] == judge_model.model_id
    assert saved_run["human_review"] is None
    assert saved_run["accuracy"] is None


def test_judge_rejects_models_outside_live_free_catalog(monkeypatch):
    async def fake_models():
        return []

    monkeypatch.setattr(backend_api, "load_openrouter_models", fake_models)
    response = client.post(
        "/api/runs/does-not-matter/judge",
        json={"judge_model_id": "provider/paid-model"},
    )

    assert response.status_code == 400


def test_parse_judge_result_rejects_non_reference_omissions():
    with pytest.raises(ValueError, match="outside the supplied expected-fact list"):
        backend_api.parse_judge_result(
            '{"claims":[],"omitted_facts":["invented expected fact"],"rationale":"x"}',
            ["Paris"],
        )
