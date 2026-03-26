import ollama
from core.config import PARSER_MODEL

def validate_questions_against_notes(questions: list, notes: str) -> list:
    import ollama
    from core.config import PARSER_MODEL

    print(f"[Validator Agent] Checking questions against notes...")
    valid      = []
    rejected   = 0

    for q in questions:
        prompt = f"""You are a strict exam validator for a university course.

STUDENT NOTES:
{notes}

QUESTION TO VALIDATE:
"{q.text}"

TASK:
Check if a student can answer this question using ONLY the notes above.

STRICT RULES:
1. Answer YES only if the notes contain the EXACT concept being asked
2. Answer NO if the answer requires ANY outside knowledge not in the notes
3. Answer NO if the notes only briefly mention the topic without enough detail
4. Answer NO if the question asks for code/program and no code example exists in notes
5. Answer NO if the question compares two concepts and notes only cover one of them

Reply with ONLY this format:
VERDICT: YES or NO
REASON: one line explanation"""

        try:
            response = ollama.chat(
                model=PARSER_MODEL,
                messages=[{"role": "user", "content": prompt}],
                options={"num_predict": 100, "temperature": 0}
            )
            text = response['message']['content'].strip()

            import re
            verdict_match = re.search(r'VERDICT:\s*(YES|NO)', text, re.IGNORECASE)
            reason_match  = re.search(r'REASON:\s*(.+)',       text, re.IGNORECASE)

            verdict = verdict_match.group(1).upper() if verdict_match else "NO"
            reason  = reason_match.group(1).strip()  if reason_match  else "No reason given"

            if verdict == "YES":
                valid.append(q)
            else:
                rejected += 1
                print(f"  ❌ Rejected Q{q.id}: '{q.text}...' — {reason}")

        except Exception as e:
            print(f"  ⚠️  Validator error on Q{q.id}: {e} — keeping question")
            valid.append(q)   # keep on error to avoid losing questions

    print(f"[Validator Agent] ✅ {len(valid)} valid | ❌ {rejected} rejected")
    return valid
