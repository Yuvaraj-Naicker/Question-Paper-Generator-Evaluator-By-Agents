import re
import ollama
from core.schemas import GradedAnswer, StudentResult, PERSONA_K_ABILITY
from core.config import GRADER_MODEL
from agents.teacher_agent import safe_ollama_chat

# ─────────────────────────────────────────────────────────────
# HELPER — Expected quality per persona × K level
# ─────────────────────────────────────────────────────────────

GRADER_LANGUAGE_RULE = (
    "IMPORTANT: Write ALL feedback in ENGLISH only. "
    "Do not use any other language under any circumstances."
)

GRADER_FAIRNESS_RULE = (
    "FAIRNESS RULE: A TOPPER answer must always score "
    ">= AVERAGE answer for the same question. "
    "A AVERAGE answer must always score >= SLOW answer."
)


def get_grading_expectation(persona: str, k_level: str, marks: int) -> str:
    ability = PERSONA_K_ABILITY.get(persona, {}).get(k_level, "NONE")

    if ability == "FULL":
        return (
            f"This persona is EXPECTED to answer this K{k_level} question fully. "
            f"Award full {marks} marks if the answer is complete and correct. "
            f"Deduct only for factual errors or missing key points."
        )
    elif ability == "PARTIAL":
        return (
            f"This persona is EXPECTED to give only a partial answer to this K{k_level} question. "
            f"Award 50-75% of marks if the approach is correct but incomplete. "
            f"Do NOT penalise for not finishing — reward what is correct."
        )
    else:  # NONE
        return (
            f"This persona is NOT EXPECTED to answer this K{k_level} question. "
            f"Award 0 if the answer is blank, vague, or wrong. "
            f"Award partial marks ONLY if they surprisingly show correct understanding."
        )


# ─────────────────────────────────────────────────────────────
# HELPER — Detect numerical vs theory question
# ─────────────────────────────────────────────────────────────
def detect_question_type(text: str) -> str:
    numerical_keywords = [
        "find the", "calculate", "compute", "solve for",
        "determine the value", "derive the", "prove that",
        "obtain the", "evaluate the"
    ]
    has_numbers  = any(char.isdigit() for char in text)
    is_numerical = has_numbers or any(kw in text.lower() for kw in numerical_keywords)
    return "NUMERICAL" if is_numerical else "THEORY"


# ─────────────────────────────────────────────────────────────
# HELPER — K level specific marking criteria
# ─────────────────────────────────────────────────────────────
def get_k_level_criteria(k_level: str, marks: int) -> str:
    criteria = {
        "K1": (
            "K1 (Remembering): Award marks for correct definition, list, or statement. "
            "One correct point per mark. Do NOT require elaboration."
        ),
        "K2": (
            "K2 (Understanding): Award marks for clarity of explanation. "
            "Must show understanding, not just copy definitions. "
            f"Full {marks}M for complete explanation with example."
        ),
        "K3": (
            "K3 (Applying): Award marks for correct application/code/solution. "
            "For code: full marks if logic is correct even if syntax has minor errors. "
            "For problems: award step marks — do NOT require final answer for partial credit."
        ),
        "K4": (
            "K4 (Analyzing): Award marks for structured analysis, comparison, or discussion. "
            "Look for: identification of components, comparison points, analytical depth. "
            f"Full {marks}M only for complete multi-point analysis."
        ),
        "K5": (
            "K5 (Evaluating): Award marks for justified opinion, critique, or assessment. "
            "Look for: reasoning quality, use of evidence, logical conclusion. "
            f"Full {marks}M only for a well-reasoned, evidence-backed evaluation."
        ),
    }
    return criteria.get(k_level, "Award marks based on accuracy and completeness.")


# ─────────────────────────────────────────────────────────────
# MAIN — Grade one student's answer sheet
# ─────────────────────────────────────────────────────────────
def grade_student(sheet, paper, notes: str) -> StudentResult:
    from core.prompts import GRADER_PROMPT

    q_map = {q.id: q for q in paper.questions}

    # Build all Q+A pairs in one block
    qa_block = ""
    for ans in sheet.answers:
        q = q_map.get(ans.question_id)
        if not q:
            continue
        k = getattr(q, 'k_level', 'K1')
        qa_block += (
            f"Q{q.id} [{q.marks}M | {q.difficulty} | {k} | U{q.unit}]:\n"
            f"Question: {q.text}\n"
            f"Answer: {ans.answer_text}\n\n"
        )

    prompt = (
        f"{GRADER_LANGUAGE_RULE}\n"
        f"{GRADER_FAIRNESS_RULE}\n\n"
        f"You are grading a {sheet.persona} student exam.\n\n"
        f"Notes reference:\n{notes[:1500]}\n\n"
        f"Grade ALL questions below:\n\n{qa_block}\n\n"
        f"Return ONLY a JSON array:\n"
        f'[{{"question_id": 1, "marks_obtained": 1.5, "feedback": "one line"}}]\n'
        f"Grade ALL {len(sheet.answers)} questions. Be fair."
    )

    raw     = safe_ollama_chat(GRADER_MODEL, prompt)
    results = []

    try:
        import json, re
        match = re.search(r'\[.*\]', raw, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            for item in data:
                qid = item.get("question_id")
                q   = q_map.get(qid)
                if not q:
                    continue
                marks = min(float(item.get("marks_obtained", 0)), float(q.marks))
                marks = max(marks, 0.0)
                feedback = re.sub(r'K{2,}(\d)', r'K\1',
                                  item.get("feedback", "No feedback"))
                k = getattr(q, 'k_level', 'K1')
                print(f"  Q{qid} [{k}] → {marks}/{q.marks} | {feedback}")
                results.append(GradedAnswer(
                    question_id    = qid,
                    answer_text    = "",
                    marks_obtained = marks,
                    feedback       = feedback
                ))
    except Exception as e:
        print(f"  [Grader] Parse error: {e}")

    total   = sum(ga.marks_obtained for ga in results)
    possible = sum(q.marks for q in paper.questions)
    pct     = round((total / possible) * 100, 1) if possible else 0

    print(f"[Grader Agent] {sheet.persona} → {total}/{possible} = {pct}%")

    return StudentResult(
        persona        = sheet.persona,
        total_marks    = total,
        percent_score  = pct,
        graded_answers = results
    )

