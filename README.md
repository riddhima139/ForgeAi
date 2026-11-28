# ForgeAI – The Agent That Builds Agents

## Quick Start

### 1. Set up environment
```bash
cd forgeai
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Streamlit app
```bash
streamlit run app.py
```

### 4. Run a demo (no UI needed)
```bash
python demos/hr/run_demo.py
python demos/ship_spares/run_demo.py
```

### 5. Run unit tests
```bash
pytest tests/unit/ -v
```

### 6. Run integration tests (requires OPENAI_API_KEY)
```bash
pytest tests/integration/ -v
```

---

## Architecture

```
Brief + Docs
    ↓
[Intake Interviewer]  ← max 5 clarifying questions → AgentSpec
    ↓
[Groundability Guard] ← chunk + embed + ChromaDB → GroundabilityReport
    ↓
[Agent Generator]     ← system prompt + tools + retrieval → AgentArtifact v0
    ↓
[Eval Generator]      ← 20+ adversarial test cases → EvalSuite
    ↓
[Judge]               ← correctness + grounding + refusal scores → EvalResults
    ↓
[Critic-Optimizer]    ← classify failures + patch (max 3 iterations)
    ↓
[Honest Reporting]    ← A–F grade + quality report → QualityReport
```

## Module Responsibilities

| Module | Input | Output | Key Constraint |
|---|---|---|---|
| Intake Interviewer | Brief + docs | AgentSpec | ≤ 5 questions |
| Groundability Guard | Docs + spec | GroundabilityReport | 60% coverage threshold |
| Agent Generator | Spec + report | AgentArtifact | 7-section system prompt |
| Eval Generator | Spec + artifact | EvalSuite | ≥ 20 test cases, 7 categories |
| Judge | Suite + artifact | EvalResults | 3 blind rubric dimensions |
| Critic-Optimizer | Results + artifact | Improved artifact | ≤ 3 iterations |
| Honest Reporting | All artifacts | QualityReport | A/B/C/D/F grade |
| Generic Chat Runner | Artifact + query | ChatResponse | Retrieval + tool execution |

## Project Structure

```
forgeai/
├── app.py                      # Streamlit entry point
├── config.py                   # All tuneable constants
├── requirements.txt
├── .env.example
├── pipeline/
│   ├── state.py                # All Pydantic data contracts
│   └── orchestrator.py         # Pipeline coordinator
├── modules/                    # 8 core modules
│   ├── intake_interviewer.py
│   ├── groundability_guard.py
│   ├── agent_generator.py
│   ├── generic_chat_runner.py
│   ├── eval_generator.py
│   ├── judge.py
│   ├── critic_optimizer.py
│   └── honest_reporting.py
├── vector_store/
│   ├── chunker.py              # PyMuPDF + recursive chunker
│   ├── embedder.py             # SentenceTransformers / OpenAI
│   └── chroma_client.py        # ChromaDB operations
├── llm/
│   ├── client.py               # OpenAI API wrapper
│   ├── token_counter.py
│   └── prompts/                # Jinja2 templates
├── tools/                      # Calculator, date_tool, web_search_stub
├── storage/
│   └── sqlite_store.py         # Session + artifact persistence
├── ui/
│   ├── pages/                  # Streamlit pages
│   └── components/             # Progress tracker, report renderer, chat widget
├── demos/
│   ├── hr/                     # HR Policy Bot demo
│   └── ship_spares/            # Ship Spares Procurement Bot demo
└── tests/
    ├── unit/                   # Unit tests (no API key needed)
    └── integration/            # End-to-end tests (needs API key)
```

## Grade Bands

| Grade | Pass Rate | Deployment Status |
|---|---|---|
| A | ≥ 90% | ✅ Production-ready |
| B | 75–89% | ✅ Acceptable – minor gaps |
| C | 60–74% | ⚠️ Needs document enrichment |
| D | 45–59% | ❌ Major issues |
| F | < 45% | ❌ Not deployable |

## Configuration

All settings are in `config.py` and overridable via `.env`:

| Setting | Default | Description |
|---|---|---|
| `LLM_MODEL` | `gpt-4o` | Main LLM for generation |
| `LLM_MINI_MODEL` | `gpt-4o-mini` | Cheaper model for Judge/Eval |
| `EMBED_MODEL` | `all-MiniLM-L6-v2` | Local sentence embedding model |
| `USE_OPENAI_EMBEDDINGS` | `false` | Switch to OpenAI embeddings |
| `GROUNDABILITY_THRESHOLD` | `0.60` | Min coverage to proceed |
| `PASS_RATE_TARGET` | `0.90` | Optimizer stops at this rate |
| `MAX_INTAKE_QUESTIONS` | `5` | Max clarifying questions |
| `MAX_OPTIMIZER_ITERATIONS` | `3` | Max Critic-Optimizer rounds |
