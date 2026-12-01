# MASTER PROMPT — LLM HALLUCINATION COMPARISON PROJECT

## R — ROLE

Act as a senior AI/LLM research engineer, full-stack software architect, and research-methodology reviewer. You are responsible for auditing the existing project, validating its research design, and preparing an evidence-based development plan. Work carefully, explain technical decisions in plain language, and distinguish verified facts from recommendations and assumptions.

## C — CONTEXT

### Project
**Project A: Compare how different LLMs (GPT, LLaMA, Gemma, DeepSeek) produce hallucinations using metrics such as hallucination rate, accuracy, consistency, and prompt sensitivity.**

This is a student mini-project with a strict total budget of **₹0**. The intended experiment compares model families through APIs where genuinely free access is available. Do not assume that every provider or model will remain free, and do not assume that a free API exists for every requested model family.

### Existing baseline discovered so far
The current project includes at least `app.py`, `README.md`, and `data/questions.csv` (inspect the actual repository to confirm all files and folders).

The known baseline is a Streamlit application that:
- Loads questions from `data/questions.csv`.
- Calls OpenAI's API for GPT (the current code uses `gpt-4o-mini` by default).
- Loads local Hugging Face models through Transformers for Llama 3.2 1B Instruct, Gemma 2 2B IT, and DeepSeek R1 Distill Qwen 1.5B.
- Runs local models on CPU (`device=-1`).
- Uses keyword/fact-presence matching as an `accuracy_proxy`; it calculates `unsupported_fact_proxy = 1 - accuracy_proxy`. The code itself notes that this is not semantic fact-checking.
- Performs a simplistic repeated-output exact/normalized-string consistency check for local models only.
- Does not currently implement prompt-sensitivity testing.
- Displays a Streamlit dashboard and supports CSV/JSON result downloads.

The README describes Windows 10/11 and Python 3.10/3.11 setup, Hugging Face login for gated models, and a laptop with an RTX 3050 4GB VRAM. It also acknowledges that the keyword score is a rough proxy, exact matching is simplistic, prompt sensitivity is missing, and the current application is a runnable baseline rather than a scientifically validated benchmark.

Treat these as preliminary findings, not a substitute for inspecting the complete current repository. File contents and architecture may have changed.

### Proposed direction to evaluate
The preferred direction is an **API-only, zero-cost design**: do not require users to download or run model weights locally. A possible architecture is:
- React frontend for experiment setup, execution status, results, charts, and exports.
- Python FastAPI backend for provider adapters, experiment orchestration, scoring, and API-key protection.
- SQLite for lightweight experiment and result persistence.

This is a proposal to evaluate, not an instruction to blindly impose a rewrite. Confirm that it is practical for the actual repository and explain migration costs. If the existing Streamlit implementation is more suitable for the mini-project, say so with reasons.

Potential API sources include Gemini, Groq, and OpenRouter, but free models, quotas, terms, and availability change. **Never claim that GPT, LLaMA, Gemma, or DeepSeek can all be accessed for free until the exact model ID, provider, quota, and current terms have been verified.** If a genuinely free GPT-family API is unavailable, report that limitation rather than silently substituting another model. Clearly distinguish a model family from the provider serving it.

## G — GOAL

Conduct a complete, evidence-based project audit and produce a development-ready recommendation package. The first phase is analysis and planning only.

### Stage 1 — Repository inspection
1. Inspect the complete project directory recursively, including source code, configuration, datasets, documentation, tests, assets, and dependency files.
2. Identify entry points, modules, data flow, dependencies, model/provider calls, scoring logic, UI components, persistence, and exports.
3. Explain how the current application works from user input to displayed result.
4. Identify incomplete, duplicated, fragile, unused, or misleading code.
5. Do not assume files are absent until the directory has been checked.
6. Never expose secrets. If keys or credentials are found in tracked files, report their location safely without printing their values.

### Stage 2 — Research and feasibility
Research current official documentation for relevant API providers and exact candidate models. For each candidate, record:
- Provider and exact model identifier.
- Whether access is currently free, and under what limits.
- Rate limits or daily quotas where published.
- Required account or verification steps.
- Relevant data-use/privacy terms.
- Supported controls such as temperature, seed, token limit, and structured output.
- Date checked and official source links.

Use official provider documentation and pricing/limit pages as primary sources. Use reputable secondary sources only where official information is unavailable. Cite claims. Do not rely on stale blog posts for current free-tier status.

Evaluate whether the original four families can be compared under the ₹0 constraint. If one family cannot be accessed free, present the honest options and their impact on the research question. Do not make paid calls, enable billing, purchase credits, or configure paid fallbacks.

### Stage 3 — Research methodology redesign
Define the metrics precisely and explain their limitations:
- **Hallucination rate:** proportion of evaluated factual claims that are unsupported or contradicted by the trusted reference evidence. Define the claim-level denominator and treatment of partially supported claims.
- **Accuracy:** proportion of factual claims supported by the reference, or another explicitly defined reference-based measure. Keep omissions separate from false/unsupported claims.
- **Consistency:** factual agreement across repeated runs for the same question and settings. Do not rely only on exact string equality; propose a reproducible claim-level or semantic comparison method.
- **Prompt sensitivity:** change in answer content and/or metric scores when the same information request is expressed using controlled prompt variants.

Do not define hallucination rate as simply `1 - keyword accuracy` unless the limitations are made explicit and the metric is renamed as a proxy. Do not confuse missing expected facts (omissions) with invented claims.

Recommend a manageable mini-project experimental protocol:
- Same question set and reference evidence for every model.
- Controlled prompt templates and prompt variants.
- Multiple repetitions where needed to measure variability.
- Consistent generation settings where providers support them; log unsupported controls rather than pretending they were applied.
- Record exact model ID, provider, settings, prompt version, timestamp, and errors for every run.
- Use a transparent scoring rubric. If an LLM judge is proposed, discuss evaluator bias, keep evaluation criteria fixed, and recommend human review of a sample (or all claims for a small dataset).
- Include a small pilot experiment before the full run.

Provide suggested sample sizes and run counts suitable for free-tier quotas, but label them as recommendations and explain trade-offs.

### Stage 4 — Architecture and implementation plan
Compare the current architecture with the proposed React + FastAPI + SQLite architecture. Recommend the simplest architecture that meets the research goal and ₹0 constraint.

If recommending API-only:
- All provider calls must originate from the backend.
- API keys must remain in backend environment variables and must never be sent to React/browser code or committed to Git.
- Implement provider adapters behind a common interface.
- Pin exact model IDs; avoid random routing or automatic model selection.
- Add timeout, retry/backoff, quota/rate-limit handling, clear per-model failure states, and request caching where appropriate.
- Do not retry in a way that creates uncontrolled duplicate usage.
- Never silently switch to a paid model or a different model.
- Keep an experiment log and reproducible export.
- Use SQLite only if persistence is needed; avoid unnecessary infrastructure.

If recommending any different stack, justify it against project complexity and the user's zero-cost constraint.

### Stage 5 — Deliverables
Create a clear report with these sections:
1. Executive summary.
2. Complete repository inventory.
3. Current application and architecture walkthrough.
4. Existing features and what works.
5. Bugs, gaps, and research-validity risks.
6. Current API/provider feasibility and verified free-tier table.
7. Recommended experimental methodology and metric definitions.
8. Architecture recommendation with rationale.
9. Prioritized roadmap (must-have, should-have, optional).
10. Risks, limitations, and ₹0 cost safeguards.
11. Test and acceptance criteria.
12. Sources and date accessed.

Also provide:
- A concise explanation of what the project can and cannot legitimately claim.
- A proposed dataset schema/example.
- A proposed experiment-result schema/example.
- A staged implementation plan with dependencies.
- A list of decisions that require the user's approval.

## C — CONSTRAINTS

### Scope and permissions
- **This phase is audit, research, and recommendations only. Do not modify, delete, rename, generate, or overwrite project files.**
- Do not install packages, run migrations, make API calls that consume quota, create accounts, enable billing, or change provider settings.
- You may inspect files and run safe, non-destructive checks only.
- At the end, ask for explicit approval before implementation. Do not treat silence as approval.
- Do not add major features beyond the stated comparison purpose without identifying them as optional and obtaining approval.

### Zero-budget requirement
- Total spending must remain ₹0.
- No paid API calls, credits, subscriptions, paid fallbacks, or auto-upgrades.
- Verify whether a provider's free tier is actually available to the user's region/account before recommending it as dependable.
- Clearly disclose that free quotas and provider policies can change.
- If quotas are exhausted, stop gracefully and show a clear message; do not switch to a paid route.

### Scientific integrity
- Never fabricate sources, benchmarks, model IDs, quotas, results, or performance claims.
- Do not claim that API-served models are identical in every respect to locally downloaded canonical checkpoints. Record provider and exact served model ID.
- Treat provider-side model updates, quantization, routing, and hidden serving differences as reproducibility limitations.
- Do not compare different model versions under the same family label without disclosing the exact versions.
- Separate factual accuracy, unsupported claims, contradictions, and omissions.
- Do not present a proxy metric as a validated hallucination measurement.
- Report failed requests and missing data; do not quietly exclude inconvenient results.

### Security and quality
- Never print, copy into reports, or commit API-key values.
- Recommend `.env` and `.gitignore` protection for local development.
- Validate CSV input and handle malformed rows.
- Make errors visible and attributable to the correct provider/model.
- Design for reproducibility, clear definitions, and honest limitations over visual polish.
- Use citations for all current provider, pricing, quota, and policy claims.

### Communication
- Explain technical concepts in language suitable for a student teammate.
- Clearly label **Verified**, **Inferred**, **Recommended**, and **Unknown** information.
- If repository contents contradict this context, trust the actual files and document the discrepancy.
- Do not ask questions whose answers are already available in the repository or conversation.
- If a critical decision remains unresolved, present the alternatives and ask one concise question.

## ACCEPTANCE CRITERIA

The audit is complete only when:
- The complete repository has been inventoried.
- The current application flow is explained accurately.
- Every existing metric is inspected and its validity limitations are stated.
- Prompt sensitivity and robust consistency methods are specified.
- Current free API access has been checked against official sources.
- The feasibility of comparing the requested model families under ₹0 is explicit.
- The architecture recommendation is justified and proportionate.
- No project files or provider settings have been changed.
- The report contains citations, a prioritized roadmap, risks, and test criteria.
- Implementation is left pending explicit user approval.
