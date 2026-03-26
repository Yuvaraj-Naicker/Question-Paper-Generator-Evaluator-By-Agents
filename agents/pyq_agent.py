import ollama
from core.config import PARSER_MODEL
from agents.teacher_agent import parse_questions_response


def extract_pyq_questions(pyq_content: str, count: int = 3):
    """Extract 2-3 best questions from previous year paper."""
    print(f"[PYQ Agent] Extracting {count} questions from previous year paper...")

    prompt = f"""You are a university professor. Read this previous year question paper.
Select the {count} most important and commonly repeated questions.

PREVIOUS YEAR PAPER:
{pyq_content}

Return ONLY a JSON array of the {count} selected questions:
[{{"id": 1, "text": "question text", "marks": 2, "difficulty": "MEDIUM", "unit": 1, "bloom_level": "Understand"}}]

Rules:
- Pick questions that test core concepts
- Mix of 2M and 10M if available
- Return ONLY JSON, no explanation"""

    response = ollama.chat(
        model=PARSER_MODEL,
        messages=[{"role": "user", "content": prompt}]
    )

    paper = parse_questions_response(response['message']['content'])
    if paper:
        print(f"[PYQ Agent] Extracted {len(paper.questions)} PYQ questions.")
        return paper.questions
    return []
