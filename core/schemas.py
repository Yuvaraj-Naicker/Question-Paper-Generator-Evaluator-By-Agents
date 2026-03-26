from pydantic import BaseModel
from typing import List, Literal


Difficulty  = Literal["EASY", "MEDIUM", "HARD"]
Persona     = Literal["SLOW", "AVERAGE", "TOPPER"]
KLevel      = Literal["K1", "K2", "K3", "K4", "K5"]


# ── K Level metadata — used across all agents ────────────────
K_LEVEL_META = {
    "K1": {
        "name":    "Remembering",
        "verbs":   ["Define", "List", "State", "Name", "Recall"],
        "difficulty": "EASY",
    },
    "K2": {
        "name":    "Understanding",
        "verbs":   ["Explain", "Describe", "Summarize", "Outline"],
        "difficulty": "EASY",    # can be EASY or MEDIUM
    },
    "K3": {
        "name":    "Applying",
        "verbs":   ["Apply", "Write", "Solve", "Implement", "Use"],
        "difficulty": "MEDIUM",
    },
    "K4": {
        "name":    "Analyzing",
        "verbs":   ["Analyze", "Compare", "Differentiate", "Contrast", "Discuss"],
        "difficulty": "HARD",
    },
    "K5": {
        "name":    "Evaluating",
        "verbs":   ["Evaluate", "Justify", "Assess", "Critique", "Judge"],
        "difficulty": "HARD",
    },
}


# ── Who can answer what K level ───────────────────────────────
PERSONA_K_ABILITY = {
    "SLOW": {
        "K1": "FULL",       # Always answers correctly
        "K2": "PARTIAL",    # Basic explanation only
        "K3": "NONE",       # Cannot apply
        "K4": "NONE",       # Cannot analyze
        "K5": "NONE",       # Cannot evaluate
    },
    "AVERAGE": {
        "K1": "FULL",       # Always correct
        "K2": "FULL",       # Good explanation
        "K3": "PARTIAL",    # Attempts with minor errors
        "K4": "PARTIAL",    # Basic analysis only
        "K5": "NONE",       # Cannot evaluate
    },
    "TOPPER": {
        "K1": "FULL",       # Perfect
        "K2": "FULL",       # Perfect
        "K3": "FULL",       # Complete implementation
        "K4": "FULL",       # Strong analysis
        "K5": "PARTIAL",    # Good attempt with minor gaps
    },
}


# ── Target K level distribution per paper ────────────────────
K_LEVEL_TARGETS = {
    "2M":  {"K1": 3, "K2": 3, "K3": 2, "K4": 2, "K5": 0},   # 10 × 2M
    "10M": {"K1": 0, "K2": 0, "K3": 1, "K4": 1, "K5": 1},   # 3 × 10M
}


class Question(BaseModel):
    id:          int
    unit:        int
    text:        str
    marks:       int
    difficulty:  Difficulty
    bloom_level: str        # keeps backward compat
    k_level:     KLevel = "K1"   # ← NEW — K1 to K5


class QuestionPaper(BaseModel):
    subject:     str
    total_marks: int
    questions:   List[Question]


class StudentAnswer(BaseModel):
    question_id: int
    answer_text: str


class StudentAnswerSheet(BaseModel):
    persona: Persona
    answers: List[StudentAnswer]


class GradedAnswer(BaseModel):
    question_id:    int
    marks_obtained: float
    feedback:       str
    answer:         str = ""


class StudentResult(BaseModel):
    persona:        Persona
    graded_answers: List[GradedAnswer]
    total_marks:    float
    percent_score:  float


class DifficultyIssue(BaseModel):
    persona:    Persona
    actual_score: float
    target_min: float
    target_max: float
    verdict:    Literal["TOO_EASY", "TOO_HARD", "OK"]


class EvaluationResult(BaseModel):
    student_results:      List[StudentResult]
    issues:               List[DifficultyIssue]
    decision:             Literal["ACCEPT", "REVISE"]
    revision_instructions: str
