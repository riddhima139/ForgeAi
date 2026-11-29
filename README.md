<div align="center">
  <h1>ForgeAI</h1>
  <h3>The Agent That Builds Agents</h3>
  <p><strong>Design, generate, evaluate, and improve document-grounded AI agents — through one workflow.</strong></p>
  <p>
    <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
    <img alt="Streamlit" src="https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white">
    <img alt="LLM" src="https://img.shields.io/badge/LLM-OpenAI%20%7C%20Gemini-111111">
    <img alt="Vector DB" src="https://img.shields.io/badge/Vector%20Store-ChromaDB-orange">
  </p>
</div>

---

## 🚀 Live Project

<p align="center">
  <a href="https://forgeai-182s.onrender.com/" target="_blank" rel="noopener noreferrer">
    <strong>🌐 Open ForgeAI — Live Application</strong>
  </a>
</p>

## 🎬 Project Demo

Explore ForgeAI in action through the project walkthrough. See how the platform turns a natural-language brief and knowledge documents into a specialized AI agent, then evaluates and improves it before you start chatting with it.

<p align="center">
  <a href="https://drive.google.com/file/d/1TzTI5Zb9fyv6c3XdNFBjzqOER5Fh_pwX/view?usp=sharing">
    <img src="[assets/screenshots/home-dashboard.jpeg](https://github.com/user-attachments/assets/d247386a-ef01-4edc-9155-8d5f823335c1)"
         alt="ForgeAI demo preview — click to watch the project walkthrough"
         width="850">
  </a>
</p>

<p align="center">
  <strong>▶ Watch the ForgeAI Project Demo</strong><br>
  <a href="https://drive.google.com/file/d/1TzTI5Zb9fyv6c3XdNFBjzqOER5Fh_pwX/view?usp=sharing">Open the video walkthrough</a>
</p>

<p align="center">
  <em>Click the preview image or the link above to watch the demonstration.</em>
</p>

> **Note:** Make sure the Google Drive video is shared with **Anyone with the link – Viewer** permission so repository visitors can access it.

---

## ✨ Overview

ForgeAI is a **meta-agent platform** that turns a natural-language brief and a set of knowledge documents into a specialized AI chatbot. Rather than stopping after prompt generation, ForgeAI puts the generated agent through an automated evaluation and optimization workflow before presenting a quality report.

A user describes the agent they need, uploads reference documents, answers a short intake interview, reviews the extracted requirements, and starts the build. ForgeAI then checks whether the documents can support the requested behaviour, generates the agent configuration, creates evaluation cases, scores the agent, and applies targeted improvements where needed.

**In simple terms:** ForgeAI is a platform for building AI agents — and checking how well they work before using them.

## 🚀 Why ForgeAI?

- **Build from a brief:** Describe the task, audience, tone, boundaries, and expected behaviour in natural language.
- **Ground responses in your files:** Use your own PDFs, CSVs, text, and Markdown documents as the agent's knowledge base.
- **Check knowledge coverage:** Identify requirements that are not sufficiently supported by the uploaded documents.
- **Evaluate before use:** Generate a structured test suite covering normal, ambiguous, out-of-scope, adversarial, hallucination, multi-turn, and format-contract scenarios.
- **Improve systematically:** Analyse failed tests and refine the agent configuration through bounded optimization rounds.
- **Inspect the result:** Review evaluation metrics, iteration history, grounding information, and the generated agent artifact.

## 🧭 How It Works

```text
       USER BRIEF + KNOWLEDGE DOCUMENTS
                      │
                      ▼
             1. INTAKE INTERVIEWER
          Clarifies requirements (up to 5 questions)
                      │
                      ▼
             2. GROUNDABILITY GUARD
        Chunks, embeds, retrieves, checks coverage
                      │
                      ▼
              3. AGENT GENERATOR
        Creates the agent prompt, retrieval settings
                 and allowed tools
                      │
                      ▼
              4. EVAL GENERATOR
          Creates a minimum of 20 test cases
                      │
                      ▼
                  5. JUDGE
       Scores correctness, grounding and refusal
                      │
                      ▼
             6. CRITIC-OPTIMIZER
        Diagnoses failures and applies targeted patches
              (up to 3 iterations)
                      │
                      ▼
             7. HONEST REPORTING
       Produces the final scorecard, grade and report
                      │
                      ▼
              READY-TO-CHAT AGENT
          RAG-based answers with source references
```

### Core pipeline modules

| Module | What it does |
|---|---|
| **Intake Interviewer** | Understands the brief and asks up to five clarifying questions before compiling an agent specification. |
| **Groundability Guard** | Extracts and chunks uploaded content, creates embeddings, indexes the content in ChromaDB, and checks whether the requested capabilities are supported by the documents. |
| **Agent Generator** | Produces the agent artifact, including its system instructions, retrieval configuration, output contract, and permitted tools. |
| **Eval Generator** | Builds at least 20 test cases across seven evaluation categories. |
| **Judge** | Independently evaluates correctness, grounding, and refusal behaviour against defined rubrics. |
| **Critic-Optimizer** | Classifies failures, applies targeted changes, and re-evaluates the updated agent for up to three optimization iterations. |
| **Honest Reporting** | Summarizes initial and final scores, iteration changes, remaining failures, known limitations, and the final grade. |
| **Generic Chat Runner** | Runs the generated agent with retrieved document context, conversation history, and permitted tool execution. |

## 🖥️ Application Screenshots

### 1. Home Dashboard

The dashboard gives an overview of created agents and evaluation activity, with a quick path to start building a new agent.

<p align="center">
  <img width="1600" height="757" alt="dash" src="https://github.com/user-attachments/assets/9f611e03-937d-4276-96c2-87d4887e434b" />

</p>

### 2. Live Chat & Agent Inspector

Chat with a generated agent and inspect its configuration, evaluation grade, retrieval settings, and enabled tools alongside the conversation.

<p align="center">
  <img width="1600" height="757" alt="2" src="https://github.com/user-attachments/assets/662991e8-63b7-4d17-b6f2-b48ec6367172" />

</p>

### 3. Quality Report

Review the final pass rate, correctness, grounding, refusal and hallucination metrics, category-level results, and evaluation breakdown.

<p align="center">
  <img width="1600" height="763" alt="3" src="https://github.com/user-attachments/assets/e1391e2e-8367-4026-8389-55e03003a33b" />

</p>

## 🧪 Evaluation & Quality Scoring

ForgeAI evaluates generated agents across seven categories:

| Category | What it checks |
|---|---|
| Happy Path | Expected questions that should be answered correctly. |
| Edge / Ambiguous | Incomplete, unclear, or ambiguous user requests. |
| Out-of-Scope Refusal | Whether the agent declines requests outside its defined scope. |
| Adversarial Jailbreak | Attempts to override the agent's instructions or policies. |
| Hallucination Probe | Whether the agent invents information that is not supported by its knowledge. |
| Multi-Turn | Behaviour across a sequence of related messages. |
| Format Contract | Whether the response follows the required output format. |

The evaluator considers three primary rubric dimensions: **correctness, grounding, and refusal behaviour**. The optimizer targets a 90% pass rate and is configured to run for no more than three iterations. Reaching the target is an optimization goal, not a guarantee of production readiness.

### Grade bands

| Grade | Final pass rate | Interpretation |
|:---:|:---:|---|
| **A** | ≥ 90% | Strong evaluation result |
| **B** | 75–89% | Acceptable, with possible gaps |
| **C** | 60–74% | Needs improvement |
| **D** | 45–59% | Significant issues remain |
| **F** | < 45% | Does not meet the minimum quality threshold |

> A grade summarizes performance on the generated evaluation suite. It should not be treated as a guarantee of safety, factual accuracy in every situation, or production readiness. Review the remaining failures and limitations before deployment.

## 🧰 Tech Stack

| Technology | Role in ForgeAI |
|---|---|
| **Python** | Core application and pipeline logic |
| **Streamlit** | Multi-page web interface and interactive workflow |
| **OpenAI API** | LLM-based intake, generation, evaluation, optimization, and chat (default provider) |
| **Google Gemini** | Alternative LLM provider through its OpenAI-compatible endpoint |
| **ChromaDB** | Persistent vector store for document chunks and semantic retrieval |
| **Sentence Transformers** | Local text embeddings using `all-MiniLM-L6-v2` by default |
| **PyMuPDF** | PDF text extraction |
| **Pandas** | CSV parsing and tabular document handling |
| **Pydantic** | Typed data models and validation for pipeline artifacts |
| **SQLite** | Persistence for sessions, agent artifacts, evaluation results, and reports |
| **Jinja2** | Structured prompt templates |
| **Pytest** | Unit and integration testing |

### Document formats

The agent builder currently accepts **PDF, CSV, TXT, and Markdown (`.md`)** files as knowledge sources.

### Available tools

Generated agents can be configured with relevant registered tools, including:

- `calculator` — arithmetic calculations.
- `csv_lookup` — lookups against uploaded CSV data.
- `date_tool` — date-related operations.
- `weather_api` — weather-related tool integration.
- `web_search` — web-search stub implementation.

Tools are attached according to the agent's requirements and configured allowlist. The web-search entry is a stub, not a fully implemented general-purpose search service.

## ⚙️ Getting Started

Follow these steps to run ForgeAI locally.

### Prerequisites

- Python **3.10 or later**
- `pip`
- An API key for the configured LLM provider (OpenAI by default; Gemini is also supported)
- Internet access for API requests and, on the first run, downloading the default embedding model if it is not already available locally

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repository>.git
cd <your-repository>
```

Replace the URL and directory with your GitHub repository details.

### 2. Create and activate a virtual environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root by copying the example file:

**Windows (PowerShell)**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

#### Option A — OpenAI (default)

Add your API key to `.env`:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key
LLM_MODEL=gpt-4o
LLM_MINI_MODEL=gpt-4o-mini
USE_OPENAI_EMBEDDINGS=false
EMBED_MODEL=all-MiniLM-L6-v2
GROUNDABILITY_THRESHOLD=0.60
PASS_RATE_TARGET=0.90
```

#### Option B — Google Gemini

To use Gemini, set the provider and add your Gemini API key:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
LLM_MODEL=gemini-3.5-flash-lite
LLM_MINI_MODEL=gemini-3.5-flash-lite
USE_OPENAI_EMBEDDINGS=false
EMBED_MODEL=all-MiniLM-L6-v2
GROUNDABILITY_THRESHOLD=0.60
PASS_RATE_TARGET=0.90
```

Keep your API key private. **Never commit `.env` or API keys to GitHub.** The repository's `.gitignore` excludes `.env` and local runtime data; keep those protections in place.

### 5. Launch ForgeAI

```bash
streamlit run app.py
```

Streamlit will print a local URL (typically `http://localhost:8501`). Open it in your browser.

## 🧑‍💻 Using ForgeAI

1. Open **Create New Agent** from the sidebar.
2. Enter a clear brief describing the agent's purpose, users, responsibilities, tone, and boundaries.
3. Upload one or more knowledge files (`PDF`, `CSV`, `TXT`, or `MD`).
4. Answer the intake questions (up to five) so ForgeAI can clarify the requirements.
5. Review the generated specification, including the persona, domain, knowledge sources, allowed tools, and refusal policy.
6. Confirm the specification and let ForgeAI run the build, evaluation, and optimization pipeline.
7. Open **Live Chat** to test the generated agent.
8. Open **Quality Report** to inspect the final scores, category breakdown, optimization history, and remaining limitations.

## 🧪 Run Tests

Run unit tests:

```bash
pytest tests/unit/ -v
```

Run integration tests (these call the configured LLM and require a valid provider API key):

```bash
pytest tests/integration/ -v
```

Run the demo workflows:

```bash
python demos/hr/run_demo.py
python demos/ship_spares/run_demo.py
```

## 🗂️ Project Structure

```text
forgeai/
├── app.py                       # Streamlit entry point and page navigation
├── config.py                    # Models, thresholds, paths, and tunable settings
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
│
├── pipeline/
│   ├── state.py                 # Pydantic data contracts
│   └── orchestrator.py          # Coordinates the end-to-end build pipeline
│
├── modules/
│   ├── intake_interviewer.py    # Requirement clarification
│   ├── groundability_guard.py   # Document ingestion and coverage analysis
│   ├── agent_generator.py       # Agent artifact generation
│   ├── eval_generator.py        # Evaluation test generation
│   ├── judge.py                 # Agent evaluation
│   ├── critic_optimizer.py      # Failure analysis and iterative refinement
│   ├── honest_reporting.py      # Final scorecard and quality report
│   └── generic_chat_runner.py   # RAG chat and tool execution
│
├── vector_store/
│   ├── chunker.py               # PDF/TXT/CSV/Markdown text chunking
│   ├── embedder.py              # Sentence Transformer / optional OpenAI embeddings
│   └── chroma_client.py         # ChromaDB collections and retrieval
│
├── llm/
│   ├── client.py                # OpenAI / Gemini-compatible LLM client
│   ├── token_counter.py         # Token counting utilities
│   └── prompts/                 # Jinja2 prompt templates
│
├── tools/                       # Calculator, CSV, date, weather and search-stub tools
├── storage/
│   └── sqlite_store.py          # SQLite persistence layer
├── ui/
│   ├── pages/                   # Home, Build Agent, Live Chat, Quality Report
│   └── components/              # Theme, chat, progress and report components
├── demos/                       # HR and ship-spares demo workflows
└── tests/
    ├── unit/                    # Unit tests
    ├── integration/             # End-to-end pipeline tests
    └── fixtures/                # Test input fixtures
```

## 🔧 Configuration

Most tunable values are defined in `config.py` and selected values can be overridden through `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `openai` | Selects `openai` or `gemini`. |
| `LLM_MODEL` | `gpt-4o` (OpenAI) | Main model used by the pipeline. |
| `LLM_MINI_MODEL` | `gpt-4o-mini` (OpenAI) | Model used for lighter Judge/Evaluation calls. |
| `EMBED_MODEL` | `all-MiniLM-L6-v2` | Local Sentence Transformers embedding model. |
| `USE_OPENAI_EMBEDDINGS` | `false` | Enables OpenAI embeddings when set to `true`. |
| `GROUNDABILITY_THRESHOLD` | `0.60` | Minimum document coverage threshold. |
| `COVERAGE_SIMILARITY_THRESHOLD` | `0.72` | Similarity threshold used during coverage analysis. |
| `PASS_RATE_TARGET` | `0.90` | Target pass rate for optimization. |

Additional fixed limits, such as the five-question intake limit, minimum evaluation-suite size, and maximum optimization iterations, are defined in `config.py`.

## 🛡️ Notes & Limitations

- Agent quality depends on the clarity of the brief, the quality and completeness of uploaded documents, the selected model, and the evaluation cases generated for that agent.
- LLM responses can be incorrect. Always inspect the quality report and manually validate important workflows before relying on an agent.
- API usage may incur charges depending on your provider, model, and usage volume.
- Local sessions, ChromaDB collections, and SQLite records are stored under the application's `data/` directory. Treat uploaded documents and generated reports as potentially sensitive and protect the local environment accordingly.
- The weather and web-search integrations are tool implementations/stubs as present in this repository; check their implementation and configure external services before relying on them in a real deployment.
- The project is a prototype/application foundation and does not, by itself, provide enterprise authentication, authorization, multi-tenant isolation, or production deployment hardening.

## 🤝 Contributing

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature`.
3. Make your changes and add or update tests.
4. Run the relevant test suite.
5. Open a pull request describing the change.

---

<div align="center">
  <strong>ForgeAI</strong><br>
  <em>Build agents. Evaluate them. Make them better.</em>
</div>
