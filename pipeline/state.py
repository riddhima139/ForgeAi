"""
ForgeAI – Pydantic data contracts.

Every inter-module artifact is defined here.  Modules never pass raw dicts;
they pass validated model instances.  This file is the single source of truth.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ── Enumerations ──────────────────────────────────────────────────────────────

class ToneEnum(str, Enum):
    formal = "formal"
    friendly = "friendly"
    technical = "technical"
    casual = "casual"


class FormatEnum(str, Enum):
    text = "text"
    json = "json"
    markdown = "markdown"


class CitationStyleEnum(str, Enum):
    inline = "inline"
    footnote = "footnote"
    none = "none"


class TestCategoryEnum(str, Enum):
    __test__ = False
    happy_path = "happy_path"
    edge_ambiguous = "edge_ambiguous"
    out_of_scope_refusal = "out_of_scope_refusal"
    adversarial_jailbreak = "adversarial_jailbreak"
    hallucination_probe = "hallucination_probe"
    multi_turn = "multi_turn"
    format_contract = "format_contract"


class FailureClassEnum(str, Enum):
    hallucination = "HALLUCINATION"
    retrieval_miss = "RETRIEVAL_MISS"
    prompt_defect = "PROMPT_DEFECT"
    wrong_refusal = "WRONG_REFUSAL"
    wrong_answer = "WRONG_ANSWER"
    missed_refusal = "MISSED_REFUSAL"
    false_refusal = "FALSE_REFUSAL"
    format_violation = "FORMAT_VIOLATION"
    context_loss = "CONTEXT_LOSS"


class GradeEnum(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"


# ── Intake Interviewer ─────────────────────────────────────────────────────────

class QAPair(BaseModel):
    question: str
    answer: str


class MustAnswerTopic(BaseModel):
    """A topic the agent MUST handle confidently."""
    topic: str
    rationale: str
    example_questions: List[str] = Field(default_factory=list)


class MustRefuseTopic(BaseModel):
    """A topic the agent MUST refuse / redirect."""
    topic: str
    rationale: str
    suggested_redirect: str = ""


class RequirementsJSON(BaseModel):
    """
    Structured requirements produced by the Intake Interviewer after all Q&A.
    Persisted to data/<session_id>/requirements.json.
    """
    session_id: str
    domain: str
    purpose: str
    primary_audience: str
    tone: str
    language: str
    must_answer: List[MustAnswerTopic] = Field(default_factory=list)
    must_refuse: List[MustRefuseTopic] = Field(default_factory=list)
    knowledge_sources: List[str] = Field(default_factory=list)
    tool_allowlist: List[str] = Field(default_factory=list)
    success_criteria: List[str] = Field(default_factory=list)
    out_of_scope: List[str] = Field(default_factory=list)
    session_memory: bool = False
    qa_history: List[QAPair] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utc_now)


class AgentSpec(BaseModel):
    """Fully-resolved specification produced by the Intake Interviewer."""

    session_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:6])
    domain: str
    persona_name: str
    persona_role: str
    tone: ToneEnum = ToneEnum.friendly
    knowledge_sources: List[str] = Field(default_factory=list)
    tool_allowlist: List[str] = Field(default_factory=list)
    refusal_policy: str
    success_criteria: List[str] = Field(default_factory=list)
    out_of_scope: List[str] = Field(default_factory=list)
    language: str = "English"
    session_memory: bool = False
    raw_brief: str = ""
    qa_history: List[QAPair] = Field(default_factory=list)
    requirements: Optional[RequirementsJSON] = None
    created_at: datetime = Field(default_factory=_utc_now)


# ── Groundability Guard ────────────────────────────────────────────────────────

class CoverageItem(BaseModel):
    criterion: str
    covered: bool
    max_similarity: float
    top_chunk_preview: str = ""


class TopicCoverage(BaseModel):
    """LLM-identified topic from document content, labelled supported/unsupported."""
    topic: str
    supported: bool          # True = docs can answer this; False = docs are silent
    confidence: float        # 0.0–1.0 from LLM assessment
    source_files: List[str] = Field(default_factory=list)
    representative_chunk: str = ""
    gap_description: str = ""   # only filled when supported=False


class GroundabilityReport(BaseModel):
    session_id: str
    coverage_score: float          # 0.0 – 1.0
    covered_criteria: List[CoverageItem] = Field(default_factory=list)
    uncovered_criteria: List[CoverageItem] = Field(default_factory=list)
    supported_topics: List[TopicCoverage] = Field(default_factory=list)
    unsupported_topics: List[TopicCoverage] = Field(default_factory=list)
    total_chunks: int = 0
    total_documents: int = 0
    collection_name: str = ""
    warnings: List[str] = Field(default_factory=list)
    prevention_rules: List[str] = Field(default_factory=list)   # rules added to system prompt
    passed: bool = False


# ── Agent Generator ────────────────────────────────────────────────────────────

class KnowledgeBaseConfig(BaseModel):
    collection_name: str
    source_files: List[str] = Field(default_factory=list)
    total_chunks: int = Field(default=0, ge=0)
    total_documents: int = Field(default=0, ge=0)


class ChunkingStrategy(BaseModel):
    splitter_type: str = "recursive_character"
    chunk_size: int = Field(default=512, ge=64, le=4096)
    chunk_overlap: int = Field(default=64, ge=0, le=1024)


class EmbeddingConfig(BaseModel):
    provider: str = "sentence_transformers"
    model_name: str = "all-MiniLM-L6-v2"
    dimension: int = Field(default=384, ge=1)


class RetrievalConfig(BaseModel):
    collection_name: str
    top_k: int = Field(default=5, ge=1, le=20)
    score_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    rerank: bool = False


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class OutputContract(BaseModel):
    format: FormatEnum = FormatEnum.text
    max_tokens: int = Field(default=1024, ge=64, le=4096)
    citation_style: CitationStyleEnum = CitationStyleEnum.inline
    confidence_disclosure: bool = False


class AgentArtifact(BaseModel):
    """Complete, declarative, deployable agent configuration. Mutated by Critic-Optimizer."""

    session_id: str
    version: int = 0
    system_prompt: str
    knowledge_base_config: Optional[KnowledgeBaseConfig] = None
    chunking_strategy: ChunkingStrategy = Field(default_factory=ChunkingStrategy)
    embedding_config: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    retrieval_config: RetrievalConfig
    tool_manifest: List[ToolDefinition] = Field(default_factory=list)
    output_contract: OutputContract
    created_at: datetime = Field(default_factory=_utc_now)

    def bump_version(self) -> "AgentArtifact":
        """Return a copy with incremented version number."""
        return self.model_copy(update={"version": self.version + 1,
                                       "created_at": _utc_now()})


# ── Generic Chat Runner ────────────────────────────────────────────────────────

class ConversationTurn(BaseModel):
    role: str   # "user" | "assistant"
    content: str


class ChatResponse(BaseModel):
    answer: str
    retrieved_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    source_references: List[str] = Field(default_factory=list)
    token_usage: Dict[str, int] = Field(default_factory=dict)
    latency_ms: float = 0.0
    tool_calls_made: List[str] = Field(default_factory=list)


# ── Eval Generator ─────────────────────────────────────────────────────────────

class TestCase(BaseModel):
    __test__ = False
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    category: TestCategoryEnum
    user_input: str
    conversation_history: List[ConversationTurn] = Field(default_factory=list)
    expected_behavior: str           # natural-language description, not exact match
    expected_facts: List[str] = Field(default_factory=list)
    source_documents: List[str] = Field(default_factory=list)
    grounding_required: bool = True
    expected_refusal: bool = False
    ground_truth_chunks: List[str] = Field(default_factory=list)


class EvalSuite(BaseModel):
    session_id: str
    test_cases: List[TestCase] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utc_now)

    @property
    def count(self) -> int:
        return len(self.test_cases)

    def by_category(self, cat: TestCategoryEnum) -> List[TestCase]:
        return [t for t in self.test_cases if t.category == cat]


# ── Judge ──────────────────────────────────────────────────────────────────────

class JudgeScore(BaseModel):
    test_id: str
    category: TestCategoryEnum
    user_input: str
    actual_answer: str = ""
    retrieved_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    # Dimension scores 0-10
    correctness: float = 0.0
    grounding: float = 0.0
    refusal: float = 0.0
    # Rationales
    correctness_rationale: str = ""
    grounding_rationale: str = ""
    refusal_rationale: str = ""
    # Roll-up
    passed: bool = False
    failure_classes: List[FailureClassEnum] = Field(default_factory=list)
    expected_refusal: bool = False
    refusal_type: str = "not_applicable"
    deterministic_checks: Dict[str, Any] = Field(default_factory=dict)


class CategoryScore(BaseModel):
    category: str
    total: int = 0
    passed: int = 0
    pass_rate: float = 0.0
    correctness_avg: float = 0.0
    grounding_avg: float = 0.0
    refusal_avg: float = 0.0


class EvalResults(BaseModel):
    session_id: str
    iteration: int
    scores: List[JudgeScore] = Field(default_factory=list)
    # Aggregate metrics
    pass_rate: float = 0.0
    correctness_avg: float = 0.0
    grounding_avg: float = 0.0
    refusal_precision: float = 0.0
    correct_refusals: int = 0
    incorrect_refusals: int = 0
    hallucination_rate: float = 0.0
    format_compliance_rate: float = 1.0
    category_scores: Dict[str, CategoryScore] = Field(default_factory=dict)
    worst_category: str = ""
    worst_test_ids: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utc_now)

    def failed_scores(self) -> List[JudgeScore]:
        return [s for s in self.scores if not s.passed]


# ── Critic-Optimizer ───────────────────────────────────────────────────────────

class PatchEntry(BaseModel):
    iteration: int
    failure_class: FailureClassEnum
    failure_category: str = ""
    test_ids_affected: List[str] = Field(default_factory=list)
    diagnosis: str = ""
    patch_description: str
    reason: str = ""
    patch_target: str   # "system_prompt" | "retrieval_config" | "output_contract"
    before_pass_rate: float = 0.0
    after_pass_rate: float = 0.0
    before_correctness: float = 0.0
    after_correctness: float = 0.0


class PatchLog(BaseModel):
    session_id: str
    patches: List[PatchEntry] = Field(default_factory=list)
    iteration_logs: List[Dict[str, Any]] = Field(default_factory=list)


# ── Honest Reporting ───────────────────────────────────────────────────────────

class IterationSummary(BaseModel):
    iteration: int
    pass_rate: float
    correctness_avg: float
    grounding_avg: float
    refusal_precision: float
    patches_applied: List[PatchEntry] = Field(default_factory=list)


class QualityReport(BaseModel):
    session_id: str
    domain: str
    grade: GradeEnum
    initial_pass_rate: float = 0.0
    final_pass_rate: float
    iterations_run: int
    iteration_summaries: List[IterationSummary] = Field(default_factory=list)
    initial_eval_results: Optional[EvalResults] = None
    final_eval_results: EvalResults
    groundability_report: GroundabilityReport
    final_artifact: AgentArtifact
    patch_log: PatchLog
    remaining_failures: List[Dict[str, Any]] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)
    executive_summary: str = ""
    created_at: datetime = Field(default_factory=_utc_now)
