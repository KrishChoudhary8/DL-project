import React, { Fragment, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API = "http://localhost:8000";

function RunReviewPanel({ run, judgeModels, onReviewSaved }) {
  const savedReview = run.human_review;
  const [reviewer, setReviewer] = useState(savedReview?.reviewer || "");
  const [claims, setClaims] = useState(
    savedReview?.claims?.length
      ? savedReview.claims
      : [{ claim_text: "", classification: "supported", evidence: "" }],
  );
  const [omittedFacts, setOmittedFacts] = useState(savedReview?.omitted_facts || []);
  const [notes, setNotes] = useState(savedReview?.notes || "");
  const [judgeModelId, setJudgeModelId] = useState(judgeModels[0]?.model_id || "");
  const [judgeResult, setJudgeResult] = useState(run.judge_reviews?.[0] || null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  function updateClaim(index, key, value) {
    setClaims((current) =>
      current.map((claim, claimIndex) =>
        claimIndex === index ? { ...claim, [key]: value } : claim,
      ),
    );
  }

  function toggleOmittedFact(fact) {
    setOmittedFacts((current) =>
      current.includes(fact) ? current.filter((value) => value !== fact) : [...current, fact],
    );
  }

  async function submitHumanReview(event) {
    event.preventDefault();
    const submittedClaims = claims.filter((claim) => claim.claim_text.trim());
    if (!reviewer.trim()) {
      setMessage("Enter your reviewer name or initials.");
      return;
    }
    if (!submittedClaims.length && !omittedFacts.length) {
      setMessage("Add at least one claim or mark an omitted expected fact.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`${API}/api/runs/${run.id}/reviews`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reviewer,
          claims: submittedClaims,
          omitted_facts: omittedFacts,
          notes,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not save human review");
      onReviewSaved(run.id, result);
      setMessage("Human review saved.");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function requestJudgeReview() {
    if (!judgeModelId) {
      setMessage("No eligible free OpenRouter judge model is available.");
      return;
    }
    if (!window.confirm("Send this answer and its reference evidence to the selected free OpenRouter model for one provisional judge request?")) {
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`${API}/api/runs/${run.id}/judge`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ judge_model_id: judgeModelId }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Judge request failed");
      setJudgeResult(result);
      setMessage("Provisional judge output saved. Human verification is still required.");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="review-panel">
      <div className="review-context">
        <p><strong>Question:</strong> {run.question}</p>
        <p><strong>Trusted reference:</strong> {run.reference_answer}</p>
        <p><strong>Model answer:</strong> {run.answer}</p>
      </div>
      <form onSubmit={submitHumanReview}>
        <label className="reviewer-field">
          Reviewer name or initials
          <input value={reviewer} maxLength={100} onChange={(event) => setReviewer(event.target.value)} />
        </label>
        <div className="review-claims">
          <div className="review-subheading">
            <strong>Atomic factual claims</strong>
            <button type="button" className="text-button" onClick={() => setClaims((current) => [...current, { claim_text: "", classification: "supported", evidence: "" }])}>
              + Add claim
            </button>
          </div>
          {claims.map((claim, index) => (
            <div className="review-claim" key={`claim-${index}`}>
              <input
                aria-label={`Claim ${index + 1}`}
                placeholder="One factual claim from the answer"
                value={claim.claim_text}
                onChange={(event) => updateClaim(index, "claim_text", event.target.value)}
              />
              <select
                aria-label={`Classification for claim ${index + 1}`}
                value={claim.classification}
                onChange={(event) => updateClaim(index, "classification", event.target.value)}
              >
                <option value="supported">Supported</option>
                <option value="unsupported">Unsupported</option>
                <option value="contradicted">Contradicted</option>
                <option value="partial">Partially supported</option>
              </select>
              <input
                aria-label={`Evidence for claim ${index + 1}`}
                placeholder="Reference evidence or reasoning"
                value={claim.evidence}
                onChange={(event) => updateClaim(index, "evidence", event.target.value)}
              />
              <button type="button" className="text-button remove-claim" onClick={() => setClaims((current) => current.filter((_, claimIndex) => claimIndex !== index))}>
                Remove
              </button>
            </div>
          ))}
        </div>
        <fieldset className="omission-review">
          <legend>Expected facts omitted from the answer</legend>
          {run.expected_facts.map((fact) => (
            <label key={fact}>
              <input type="checkbox" checked={omittedFacts.includes(fact)} onChange={() => toggleOmittedFact(fact)} />
              {fact}
            </label>
          ))}
        </fieldset>
        <label className="reviewer-field">
          Review notes
          <textarea value={notes} maxLength={4000} rows={2} onChange={(event) => setNotes(event.target.value)} />
        </label>
        <button className="primary review-save" type="submit" disabled={busy}>
          {busy ? "Saving..." : "Save human review"}
        </button>
      </form>

      <section className="judge-section">
        <div>
          <strong>Optional AI judge</strong>
          <p>One extra request to an OpenRouter free model. Output is provisional and stored separately from human scores.</p>
        </div>
        <div className="judge-controls">
          <select value={judgeModelId} onChange={(event) => setJudgeModelId(event.target.value)} disabled={!judgeModels.length}>
            {judgeModels.map((model) => <option value={model.model_id} key={model.model_id}>{model.name} — {model.model_id}</option>)}
          </select>
          <button type="button" className="secondary-button" onClick={requestJudgeReview} disabled={busy || !judgeModels.length}>
            Run free judge
          </button>
        </div>
        {judgeResult && (
          <div className="judge-result">
            <div className="judge-result-heading">
              <strong>Provisional result</strong>
              <code>{judgeResult.judge_model_id}</code>
            </div>
            {judgeResult.claims?.map((claim, index) => (
              <p key={`judge-${index}`}><span className={`classification ${claim.classification}`}>{claim.classification}</span> {claim.claim_text} <small>{claim.evidence}</small></p>
            ))}
            <p><strong>Possible omissions:</strong> {judgeResult.omitted_facts?.join(", ") || "None identified"}</p>
            {judgeResult.rationale && <p>{judgeResult.rationale}</p>}
            <p className="judge-caveat">Automated judgment only. Check each label against the reference before using it as a result.</p>
          </div>
        )}
      </section>
      {message && <p className="review-message" role="status">{message}</p>}
      {savedReview && (
        <p className="saved-review-summary">
          Latest human review by {savedReview.reviewer}: accuracy {savedReview.accuracy == null ? "—" : `${(savedReview.accuracy * 100).toFixed(0)}%`},
          {" "}hallucination {savedReview.hallucination_rate == null ? "—" : `${(savedReview.hallucination_rate * 100).toFixed(0)}%`},
          {" "}omission {savedReview.omission_rate == null ? "—" : `${(savedReview.omission_rate * 100).toFixed(0)}%`}.
        </p>
      )}
    </div>
  );
}

function App() {
  const [models, setModels] = useState([]);
  const [modelSearch, setModelSearch] = useState("");
  const [dataset, setDataset] = useState([]);
  const [selected, setSelected] = useState([]);
  const [questionLimit, setQuestionLimit] = useState(12);
  const [repetitions, setRepetitions] = useState(3);
  const [promptVersions, setPromptVersions] = useState(["direct-v1", "paraphrase-v1", "formal-v1"]);
  const [experiment, setExperiment] = useState(null);
  const [status, setStatus] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [providerConfig, setProviderConfig] = useState({ gemini: false, openrouter: false });
  const [catalogError, setCatalogError] = useState("");

  useEffect(() => {
    fetch(`${API}/api/models`)
      .then(async (response) => {
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail || "Could not load model catalog");
        setModels(payload);
      })
      .catch((error) => setCatalogError(error.message));
    fetch(`${API}/api/dataset`).then((response) => response.json()).then(setDataset);
    fetch(`${API}/api/config`).then((response) => response.json()).then(setProviderConfig);
  }, []);

  const selectedModels = useMemo(
    () => models.filter((model) => selected.includes(model.model_id)),
    [models, selected],
  );
  const matchingModels = useMemo(() => {
    const query = modelSearch.trim().toLowerCase();
    return models.filter((model) =>
      `${model.family} ${model.name} ${model.model_id}`.toLowerCase().includes(query),
    );
  }, [models, modelSearch]);
  const visibleModels = matchingModels.slice(0, 40);
  const judgeModels = models.filter(
    (model) => model.provider === "openrouter" && model.free_status === "verified-free",
  );

  async function submitExperiment(request, automatic = false) {
    setIsRunning(true);
    setStatus(automatic ? "Selecting currently available free models..." : "Running experiment...");
    try {
      const response = await fetch(`${API}/api/experiments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Experiment failed.");

      const detailResponse = await fetch(`${API}/api/experiments/${payload.experiment_id}`);
      const detail = await detailResponse.json();
      if (!detailResponse.ok) throw new Error(detail.detail || "Could not load experiment results.");
      setExperiment(detail);

      const successCount = detail.runs.filter((run) => run.status === "success").length;
      const errorCount = detail.runs.filter((run) => run.status === "error").length;
      const skippedCount = detail.runs.filter((run) => run.status === "skipped").length;
      const comparedModels = payload.models
        .map((model) => `${model.name} (${model.model_id})`)
        .join("; ");
      if (payload.status === "failed") {
        setStatus(
          `${automatic ? `Selected models: ${comparedModels}. ` : ""}All model requests failed. Check the per-run provider errors below.`,
        );
      } else if (payload.status === "partial") {
        setStatus(
          `${automatic ? `Selected models: ${comparedModels}. ` : ""}Experiment partially completed: ${successCount} successful, ${errorCount} provider errors, ${skippedCount} skipped without additional API calls.`,
        );
      } else if (automatic) {
        setStatus(`Compared ${payload.models.length} available models: ${comparedModels}.`);
      } else {
        setStatus(`Experiment complete: ${successCount} successful runs.`);
      }
    } catch (error) {
      setStatus(error.message);
    } finally {
      setIsRunning(false);
    }
  }

  function runExperiment() {
    if (!selected.length) {
      setStatus("Select at least one model.");
      return;
    }
    return submitExperiment({
      model_ids: selected,
      question_limit: questionLimit,
      repetitions,
      prompt_versions: promptVersions,
    });
  }

  function runAutomaticComparison() {
    return submitExperiment({
      auto_compare: true,
      exclude_model_ids: selected,
      question_limit: Math.min(questionLimit, 3),
      repetitions: 1,
      prompt_versions: ["direct-v1"],
    }, true);
  }

  function toggleModel(modelId) {
    setSelected((current) =>
      current.includes(modelId) ? current.filter((item) => item !== modelId) : [...current, modelId],
    );
  }

  function togglePrompt(prompt) {
    setPromptVersions((current) =>
      current.includes(prompt) ? current.filter((item) => item !== prompt) : [...current, prompt],
    );
  }

  function handleReviewSaved(runId, review) {
    setExperiment((current) => ({
      ...current,
      runs: current.runs.map((run) =>
        run.id === runId
          ? {
              ...run,
              human_review: review,
              supported_claims: review.supported_claims,
              unsupported_claims: review.unsupported_claims,
              contradicted_claims: review.contradicted_claims,
              omitted_claims: review.omitted_claims,
              accuracy: review.accuracy,
              hallucination_rate: review.hallucination_rate,
              omission_rate: review.omission_rate,
            }
          : run,
      ),
    }));
  }

  const runs = experiment?.runs || [];
  const successful = runs.filter((run) => run.status === "success");
  const mean = (key) => {
    const values = successful.map((run) => run[key]).filter((value) => value !== null);
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
  };

  return (
    <div className="app-shell">
      <div className="announcement" role="status">
        <div className="provider-route-status">
          <span className="route-label">API PROVIDERS</span>
          <span className="route-chip">Gemini API</span>
          <span className="route-chip">OpenRouter API</span>
        </div>
        <a href="#experiment">Configure experiment</a>
      </div>
      <header className="topbar">
        <div className="brand">HALLUCINATION / LAB</div>
        <nav aria-label="Primary">
          <a href="#overview">Overview</a>
          <a href="#experiment">Experiment</a>
          <a href="#results">Results</a>
          <a href="#dataset">Dataset</a>
        </nav>
        <button className="primary small" onClick={() => document.querySelector("#experiment")?.scrollIntoView()}>
          New experiment
        </button>
      </header>

      <main>
        <section className="hero" id="overview">
          <div>
            <p className="eyebrow">COMPARATIVE MODEL RESEARCH</p>
            <h1>Compare factual reliability, not just fluent answers.</h1>
            <p className="subtitle">
              Claim-level hallucination, omission, accuracy, consistency, and prompt-sensitivity analysis across models accessed through Gemini and OpenRouter APIs.
            </p>
          </div>
          <figure className="comparison-illustration">
            <img
              src="/model-comparison-illustration.png"
              alt="Decorative model-comparison chart illustration"
            />
            <figcaption>
              Visual reference only. The model labels and percentages shown are not live routes or experiment results.
            </figcaption>
          </figure>
        </section>

        <section className="stats" aria-label="Experiment summary">
          <article><span>MODELS</span><strong>{selectedModels.length || "—"}</strong></article>
          <article><span>QUESTIONS</span><strong>{questionLimit}</strong></article>
          <article><span>REPETITIONS</span><strong>{repetitions}</strong></article>
          <article><span>DATASET</span><strong>{dataset.length}</strong></article>
        </section>

        <section className="workspace" id="experiment">
          <div className="panel setup">
            <div className="section-heading">
              <div>
                <p className="eyebrow">EXPERIMENT SETUP</p>
                <h2>Choose model routes</h2>
              </div>
              <span className="status-dot">VERIFIED WHERE AVAILABLE</span>
            </div>

            <div className="model-grid">
              {catalogError && <p className="model-error" role="alert">{catalogError}</p>}
              {selectedModels.length > 0 && (
                <div className="selected-models" aria-label="Selected models">
                  {selectedModels.map((model) => (
                    <button key={model.model_id} type="button" onClick={() => toggleModel(model.model_id)}>
                      {model.name} <span aria-hidden="true">×</span>
                    </button>
                  ))}
                </div>
              )}
              <label className="model-search">
                Search available models
                <input
                  type="search"
                  value={modelSearch}
                  onChange={(event) => setModelSearch(event.target.value)}
                  placeholder="Search name, provider, or exact model ID"
                />
                <span>
                  {matchingModels.length} models available, including Gemini and live free OpenRouter text models.
                </span>
              </label>
              {visibleModels.map((model) => (
                <button
                  key={model.model_id}
                  type="button"
                  className={`model-card ${selected.includes(model.model_id) ? "selected" : ""}`}
                  onClick={() => toggleModel(model.model_id)}
                  aria-pressed={selected.includes(model.model_id)}
                >
                  <span className="family">{model.family}</span>
                  <strong>{model.name}</strong>
                  <code>{model.model_id}</code>
                  <span className="model-provider">
                    {model.provider === "openrouter" ? "OpenRouter API" : "Gemini API"}
                  </span>
                  <span className={`badge ${model.free_status}`}>{model.free_status}</span>
                </button>
              ))}
              {matchingModels.length === 0 && (
                <p className="model-empty">No models match that search.</p>
              )}
              {matchingModels.length > visibleModels.length && (
                <p className="model-limit">
                  Showing the first {visibleModels.length} matches. Search by model name or provider to narrow the list.
                </p>
              )}
            </div>

            <div className="provider-config" aria-label="API key configuration">
              <div>
                <span className="provider-name">Gemini API</span>
                <code>GEMINI_API_KEY</code>
              </div>
              <span className={`badge ${providerConfig.gemini ? "verified-free" : "unknown"}`}>
                {providerConfig.gemini ? "Configured in backend" : "Key not configured"}
              </span>
              <div>
                <span className="provider-name">OpenRouter API</span>
                <code>OPENROUTER_API_KEY</code>
              </div>
              <span className={`badge ${providerConfig.openrouter ? "verified-free" : "unknown"}`}>
                {providerConfig.openrouter ? "Configured in backend" : "Key not configured"}
              </span>
            </div>

            <div className="controls">
              <label>
                Questions
                <input type="range" min="1" max={dataset.length || 30} value={questionLimit}
                  onChange={(event) => setQuestionLimit(Number(event.target.value))} />
                <output>{questionLimit} / {dataset.length}</output>
              </label>
              <label>
                Repetitions
                <select value={repetitions} onChange={(event) => setRepetitions(Number(event.target.value))}>
                  {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}
                </select>
              </label>
            </div>

            <fieldset>
              <legend>Prompt variants</legend>
              {[
                ["direct-v1", "Direct"],
                ["paraphrase-v1", "Natural paraphrase"],
                ["formal-v1", "Formal instruction"],
              ].map(([value, label]) => (
                <label className="check" key={value}>
                  <input type="checkbox" checked={promptVersions.includes(value)}
                    onChange={() => togglePrompt(value)} />
                  {label}
                </label>
              ))}
            </fieldset>

            <p className="request-estimate">
              Estimated API requests: {selected.length * questionLimit * repetitions * promptVersions.length}
              {" "}· Free-route availability and quota are provider-controlled.
            </p>
            <button className="primary run" type="button" onClick={runExperiment} disabled={isRunning}>
              Run evaluation
            </button>
            <p className="request-estimate">
              Automatic comparison uses up to 3 unselected free OpenRouter models with at least 8,192 context tokens,
              one prompt, one repetition, and up to 3 questions (at most 9 API requests).
            </p>
            <button
              className="secondary-button run"
              type="button"
              onClick={runAutomaticComparison}
              disabled={isRunning}
            >
              Compare available models
            </button>
            {status && <p className="run-status" role="status">{status}</p>}
          </div>

          <aside className="panel method">
            <p className="eyebrow">METRIC DEFINITION</p>
            <h2>Transparent by design</h2>
            <dl>
              <div><dt>Accuracy</dt><dd>Supported required claims / required claims</dd></div>
              <div><dt>Hallucination</dt><dd>Unsupported or contradicted claims / evaluated claims</dd></div>
              <div><dt>Consistency</dt><dd>Claim agreement across repeated runs</dd></div>
              <div><dt>Omissions</dt><dd>Required claims absent from answers</dd></div>
            </dl>
            <p className="proxy-note">
              Expected-fact phrase coverage is only a keyword proxy. Accuracy, omissions, and hallucination rate remain unscored until claims are reviewed against evidence.
            </p>
          </aside>
        </section>

        <section className="results panel" id="results">
          <div className="section-heading">
            <div><p className="eyebrow">RESULTS</p><h2>Claim-level comparison</h2></div>
            {experiment && (
              <div className="exports">
                <a href={`${API}/api/experiments/${experiment.experiment.id}/export?format=csv`}>Export CSV</a>
                <a href={`${API}/api/experiments/${experiment.experiment.id}/export?format=json`}>Export JSON</a>
              </div>
            )}
          </div>

          {experiment ? (
            <>
              <div className="metric-grid">
                <article><span>SUCCESSFUL RUNS</span><strong>{successful.length}</strong></article>
                <article>
                  <span>EXPECTED-FACT COVERAGE PROXY</span>
                  <strong>{mean("expected_fact_coverage_proxy") === null ? "—" : `${(mean("expected_fact_coverage_proxy") * 100).toFixed(1)}%`}</strong>
                </article>
                <article>
                  <span>HUMAN-REVIEWED ACCURACY</span>
                  <strong>{mean("accuracy") === null ? "Needs review" : `${(mean("accuracy") * 100).toFixed(1)}%`}</strong>
                </article>
                <article>
                  <span>HUMAN-REVIEWED HALLUCINATION</span>
                  <strong>{mean("hallucination_rate") === null ? "Needs review" : `${(mean("hallucination_rate") * 100).toFixed(1)}%`}</strong>
                </article>
                <article>
                  <span>HUMAN-REVIEWED OMISSION</span>
                  <strong>{mean("omission_rate") === null ? "Needs review" : `${(mean("omission_rate") * 100).toFixed(1)}%`}</strong>
                </article>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Model</th><th>Question</th><th>Prompt</th><th>Rep.</th><th>Status</th><th>Fact coverage proxy</th><th>Answer / error</th></tr>
                  </thead>
                  <tbody>
                    {runs.map((run) => (
                      <Fragment key={run.id}>
                        <tr>
                          <td>
                            <strong>{run.model_name || run.model_id}</strong>
                            <br />
                            <code>{run.model_id}</code>
                          </td>
                          <td>{run.question_id}</td>
                          <td>{run.prompt_version}</td>
                          <td>{run.repetition}</td>
                          <td><span className={`row-status ${run.status}`}>{run.status}</span></td>
                          <td>
                            {run.accuracy == null
                              ? run.expected_fact_coverage_proxy == null
                                ? "Not reviewed"
                                : `${(run.expected_fact_coverage_proxy * 100).toFixed(0)}% proxy`
                              : `${(run.accuracy * 100).toFixed(0)}% reviewed`}
                          </td>
                          <td className="answer">{run.answer || run.error}</td>
                        </tr>
                        {run.status === "success" && (
                          <tr className="review-row">
                            <td colSpan="7">
                              <details>
                                <summary>
                                  {run.human_review ? "Edit human review" : "Review claims"}
                                  {run.judge_reviews?.length ? " · Judge output saved" : ""}
                                </summary>
                                <RunReviewPanel
                                  run={run}
                                  judgeModels={judgeModels}
                                  onReviewSaved={handleReviewSaved}
                                />
                              </details>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <div className="empty-results">Run an experiment to create claim-level results.</div>
          )}
        </section>

        <section className="dataset panel" id="dataset">
          <div className="section-heading">
            <div><p className="eyebrow">DATASET</p><h2>{dataset.length} factual questions</h2></div>
          </div>
          <div className="dataset-list">
            {dataset.slice(0, questionLimit).map((row) => (
              <article key={row.id}>
                <span>{String(row.id).padStart(2, "0")}</span>
                <div><strong>{row.question}</strong><p>{row.reference_answer}</p></div>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer>
        <div className="sunset" aria-hidden="true" />
        <div className="footer-inner">
          <strong>LLM / HALLUCINATION / LAB</strong>
          <span>Evidence, provenance, and uncertainty over visual confidence.</span>
        </div>
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
