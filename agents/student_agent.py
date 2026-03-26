import json
import re
import ollama
from core.schemas import (QuestionPaper, StudentAnswerSheet,
                           StudentAnswer, PERSONA_K_ABILITY)
from core.config import STUDENT_MODEL


PERSONA_NAMES = {
    "SLOW":    "Ravi (Slow Learner)",
    "AVERAGE": "Priya (Average Student)",
    "TOPPER":  "Arjun (Topper)"
}


def get_persona_name(persona: str) -> str:
    return PERSONA_NAMES.get(persona, persona)


# ─────────────────────────────────────────────────────────────
# K LEVEL → persona behaviour map
# ─────────────────────────────────────────────────────────────
def get_answer_instruction(persona: str, k_level: str, marks: int) -> str:
    ability = PERSONA_K_ABILITY.get(persona, {}).get(k_level, "NONE")

    if ability == "FULL":
        if marks == 2:
            return "Answer this question fully and correctly. Give a complete and accurate answer."
        else:
            return "Answer this question completely. Show all steps, code, or explanation required."

    elif ability == "PARTIAL":
        if marks == 2:
            return "You know this topic partially. Write a basic answer — correct theory but incomplete. Miss one key point."
        else:
            return "Attempt this question. Write the approach and first few steps correctly. Do NOT complete it fully. Stop midway or make a minor error near the end."

    else:  # NONE
        if marks == 2:
            return "You do not know this topic well. Write a vague one-line answer or admit you are not sure."
        else:
            return "You cannot answer this question properly. Write only 1-2 lines about what you vaguely remember. Do not attempt the full solution."


# ─────────────────────────────────────────────────────────────
# PERSONA SYSTEM PROMPTS
# ─────────────────────────────────────────────────────────────
PERSONA_CONTEXT = {
    "SLOW": (
        "You are Ravi, a slow learner student writing a university exam. "
        "You have studied the notes but only remember basic definitions. "
        "You can answer K1 (Define/List) questions fully. "
        "You struggle with K2 and cannot answer K3, K4, K5 questions. "
        "Write short, simple answers. Never write code or derivations."
    ),
    "AVERAGE": (
        "You are Priya, an average student writing a university exam. "
        "You have studied well and understand most concepts. "
        "You can answer K1 and K2 fully, K3 partially (minor errors), "
        "K4 with basic attempt only. You cannot answer K5. "
        "Write clear answers but make occasional small mistakes."
    ),
    "TOPPER": (
        "You are Arjun, a top student writing a university exam. "
        "You have mastered the subject completely. "
        "You answer K1-K4 perfectly. You attempt K5 with strong reasoning "
        "but may have minor gaps. Write detailed, accurate, complete answers."
    ),
}


# ─────────────────────────────────────────────────────────────
# MAIN — Simulate student writing exam
# ─────────────────────────────────────────────────────────────
def simulate_student(persona: str, paper, notes: str):
    print(f"\n[Student Agent] {get_persona_name(persona)} is writing the exam...")

    answers = []
    context = PERSONA_CONTEXT[persona]

    for q in paper.questions:
        k_level     = getattr(q, 'k_level', 'K1')   # safe fallback
        instruction = get_answer_instruction(persona, k_level, q.marks)

        prompt = f"""{context}

NOTES YOU STUDIED:
{notes[:2000]}

QUESTION {q.id} [{q.marks}M | {q.difficulty} | K{k_level} | Unit {q.unit}]:
{q.text}

INSTRUCTION: {instruction}

Write ONLY your answer below. No labels, no JSON, just the answer:"""

        try:
            response = ollama.chat(
                model=STUDENT_MODEL,
                messages=[{"role": "user", "content": prompt}],
                options={"num_predict": 512, "temperature": 0.7}
            )
            answer_text = response['message']['content'].strip()

        except Exception as e:
            print(f"  [Error on Q{q.id}]: {e}")
            answer_text = "I don't know."

        answers.append(StudentAnswer(
            question_id=q.id,
            answer_text=answer_text
        ))

    print(f"[Student Agent] {get_persona_name(persona)} answered {len(answers)} questions.")
    return StudentAnswerSheet(persona=persona, answers=answers)
