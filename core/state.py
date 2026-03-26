from typing import TypedDict, Optional, List, Any


class PipelineState(TypedDict, total=False):

    # ── Input ─────────────────────────────────────────────────
    subject:         str
    units:           List[str]
    total_marks:     int
    notes:           str
    syllabus:        str
    pyq:             str

    # ── Paper ─────────────────────────────────────────────────
    paper:           Optional[Any]   # QuestionPaper
    best_paper:      Optional[Any]   # QuestionPaper — best so far

    # ── Student results ───────────────────────────────────────
    student_results: List[Any]       # List[StudentResult]
    best_results:    List[Any]       # List[StudentResult] — best so far

    # ── Evaluation ────────────────────────────────────────────
    evaluation:      Optional[Any]   # EvaluationResult

    # ── Loop control ──────────────────────────────────────────
    iteration:       int             # current revision count

    # ── K level tracking ──────────────────────────────────────
    k_audit:         Optional[Any]   # ← NEW: dict of K distribution per iteration
                                     #   e.g. {"2M": {"K1": 3, "K2": 3}, "10M": {"K3": 1}}

    k_history:       List[Any]       # ← NEW: K distributions across all iterations
                                     #   for trend analysis / UI display

    # ── Debug / logging ───────────────────────────────────────
    logs:            List[str]
