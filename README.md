# LLM Hallucination Analysis

React + FastAPI research dashboard for comparing models served through the Gemini API and OpenRouter API.

The supported application is in `frontend/` and `backend/`. The Streamlit file is retained only as a deprecation notice.

## 1. Requirements

- Windows 10/11
- Python 3.10 or 3.11 recommended
- Internet connection
- Gemini API key for direct Gemini calls
- OpenRouter API key for verified free OpenRouter routes
- Node.js and npm for the React frontend

## 2. Configure API keys

Copy `.env.example` to `.env`, then set only the keys for providers you use:

```text
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
OPENROUTER_API_KEY=
```

Never expose provider keys to React or commit `.env`.

## 3. Install

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
```

## 4. Run

Terminal 1:

```powershell
.\run_api.bat
```

Terminal 2:

```powershell
.\run_ui.bat
```

- React UI: `http://localhost:5173`
- FastAPI: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`

## 5. API-only comparison

- Models are called through provider APIs; this project does not run model weights locally.
- Exact Gemini and OpenRouter model IDs are shown in the UI.
- The UI loads OpenRouter's current free text-to-text models from its public model catalog; decision-only and embedding-only models are excluded.
- OpenRouter paid fallbacks are disabled.
- Gemini free-tier availability depends on account region and quota. The configured default is `gemini-3.8-flash`; override `GEMINI_MODEL` only with a model available to your API key.
- Free quotas can change; failures remain visible instead of switching to paid routes.
- Experiments are marked complete, partial, or failed based on actual model responses. After a model's first provider error, remaining requests for that model are skipped to avoid wasting quota; other selected models can continue.
- Provider, exact model ID, prompt version, repetition, settings, timestamp, and status are retained per run.
- Expected-fact phrase coverage is reported only as a proxy; accuracy, omissions, and hallucination rate stay null until claim-level review is implemented.

### Automatic model comparison

- **Compare available models** selects up to three currently listed, zero-priced OpenRouter text-generation models, excluding models already selected manually.
- It prefers distinct model organizations with at least 8,192 context tokens, then chooses the largest available context windows. This is a reproducible availability/context heuristic, not a claim that these are objectively the highest-quality models.
- To conserve free-tier quota, this button uses one prompt variant, one repetition, and at most three questions (up to nine generation requests). The selected model names and exact IDs are returned and saved with the experiment.
- Paid models and provider fallbacks remain disabled.

### Provider connectivity troubleshooting

- Gemini `404` for an unavailable model: set `GEMINI_MODEL` to an ID supported by your API key. The workspace default is `gemini-3.8-flash`.
- Gemini `503` high demand: this is a temporary provider-side capacity error; retry later.
- OpenRouter free-route `429`: the selected upstream route is rate-limited; retry later or choose another currently listed free model.
- OpenRouter guardrail/data-policy rejection: the route is blocked by account or provider policy. Review the applicable settings or choose a route allowed by those settings; the app does not bypass guardrails or fall back to paid routes.

## 6. Human review and optional judge

- Expand a successful run under **Results** to see its question, answer, and trusted reference.
- Add each atomic factual claim, classify it as supported, unsupported, contradicted, or partially supported, and attach evidence.
- Mark missing expected facts separately as omissions.
- Accuracy is supported claims divided by non-partial reviewed claims. Hallucination rate is unsupported plus contradicted claims divided by those same claims. Omission rate is selected omitted expected facts divided by all expected facts.
- Partial claims are counted separately and excluded from the accuracy/hallucination denominator.
- Reviews are versioned and include reviewer identity, evidence, and notes. The latest human review supplies the displayed validated metrics.
- The optional judge sends one explicit request to a currently listed free OpenRouter text model. Paid fallbacks are disabled. Judge output is stored separately as provisional and never changes human metrics.
- Model-judge assessments can be biased or wrong. Verify each claim and omission against the supplied reference before using the scores.
