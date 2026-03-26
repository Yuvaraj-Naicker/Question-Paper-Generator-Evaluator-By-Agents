import re
import json
import time
import ollama
from core.schemas import Question, QuestionPaper, K_LEVEL_META
from core.config import TEACHER_MODEL, PARSER_MODEL


# ─────────────────────────────────────────────────────────────
# SAFE OLLAMA CALL — retry on CUDA crash
# ─────────────────────────────────────────────────────────────
def safe_ollama_chat(model: str, prompt: str, retries: int = 2) -> str:
    for attempt in range(retries):
        try:
            response = ollama.chat(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                options={
                    "num_ctx":     4096,
                    "num_predict": 4096,
                    "temperature": 0.7,
                }
            )
            return response['message']['content']
        except Exception as e:
            print(f"  [Ollama Error attempt {attempt + 1}]: {e}")
            time.sleep(3)
    return ""


# ─────────────────────────────────────────────────────────────
# HELPER — Normalize difficulty value
# ─────────────────────────────────────────────────────────────
def normalize_difficulty(value: str, marks: int) -> str:
    value = value.upper().strip()
    if value in ("EASY", "MEDIUM", "HARD"):
        return value
    if value in ("PART_B", "LONG", "DESCRIPTIVE", "ESSAY"):
        return "HARD"
    if value in ("SHORT", "BRIEF", "SIMPLE"):
        return "EASY"
    return "HARD" if marks == 10 else "EASY"


# ─────────────────────────────────────────────────────────────
# HELPER — Normalize K level value
# ─────────────────────────────────────────────────────────────
def normalize_k_level(value: str, difficulty: str) -> str:
    value = value.upper().strip()
    if value in ("K1", "K2", "K3", "K4", "K5"):
        return value
    return {"EASY": "K1", "MEDIUM": "K3", "HARD": "K4"}.get(difficulty, "K1")


# ─────────────────────────────────────────────────────────────
# HELPER — Map K level to Bloom's name
# ─────────────────────────────────────────────────────────────
def k_to_bloom(k: str) -> str:
    return {
        "K1": "Remember",
        "K2": "Understand",
        "K3": "Apply",
        "K4": "Analyze",
        "K5": "Evaluate"
    }.get(k.upper(), "Remember")


# ─────────────────────────────────────────────────────────────
# HELPER — Strip markdown code fences
# ─────────────────────────────────────────────────────────────
def strip_markdown_fences(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r'^```(?:json)?\s*', '', raw, flags=re.IGNORECASE)
    raw = re.sub(r'\s*```$', '', raw)
    return raw.strip()


# ─────────────────────────────────────────────────────────────
# HELPER — Repair broken JSON safely
# ─────────────────────────────────────────────────────────────
def repair_json(raw: str) -> str:
    # Step 1 — strip fences
    raw = strip_markdown_fences(raw)

    # Step 2 — extract outermost { } or [ ] block
    match = re.search(r'(\{.*\}|\[.*\])', raw, re.DOTALL)
    if match:
        raw = match.group(0)

    # Step 3 — fix trailing " after digits only: "unit": 4"  →  "unit": 4
    raw = re.sub(r'(\d)"(\s*[,}\]])', r'\1\2', raw)

    # Step 4 — fix trailing commas before } or ]
    raw = re.sub(r',\s*([}\]])', r'\1', raw)

    # Step 5 — remove control characters
    raw = re.sub(r'[\x00-\x1f\x7f]', ' ', raw)

    # ⚠️ DO NOT replace single quotes — breaks text with apostrophes
    # ⚠️ DO NOT re-quote keys — breaks already valid JSON

    return raw


# ─────────────────────────────────────────────────────────────
# HELPER — Safe JSON parse with multiple fallbacks
# ─────────────────────────────────────────────────────────────
def safe_parse_json(text: str):
    """Try multiple strategies to parse LLM JSON output."""

    # Strategy 1 — strip fences + direct parse
    cleaned = strip_markdown_fences(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Strategy 2 — repair then parse
    try:
        return json.loads(repair_json(text))
    except json.JSONDecodeError:
        pass

    # Strategy 3 — fix unbalanced braces
    try:
        t             = repair_json(text)
        open_braces   = t.count('{') - t.count('}')
        open_brackets = t.count('[') - t.count(']')
        last_complete = max(t.rfind('},'), t.rfind('} '))
        if last_complete > 0:
            t = t[:last_complete + 1]
        t += (']' * max(0, open_brackets)) + ('}' * max(0, open_braces))
        t  = re.sub(r',\s*([}\]])', r'\1', t)
        return json.loads(t)
    except Exception:
        pass

    # Strategy 4 — extract individual question blocks
    try:
        blocks = re.findall(r'\{[^{}]+\}', text)
        result = []
        for block in blocks:
            block = re.sub(r',\s*([}\]])', r'\1', block)
            try:
                result.append(json.loads(block))
            except Exception:
                continue
        if result:
            return {"questions": result}
    except Exception:
        pass

    return None


# ─────────────────────────────────────────────────────────────
# HELPER — Parse LLM response into QuestionPaper
# ─────────────────────────────────────────────────────────────
def parse_questions_response(raw: str, subject: str = "Generated Paper"):
    print(f"[Teacher] Raw LLM output:\n{raw[:300]}...")

    data = None

    # Step 0 — strip fences before first attempt
    cleaned = strip_markdown_fences(raw)

    # Step 1 — direct parse on cleaned text
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Step 2 — repair then parse
    if data is None:
        try:
            data = json.loads(repair_json(raw))
        except json.JSONDecodeError:
            pass

    # Step 3 — safe_parse_json full fallback
    if data is None:
        data = safe_parse_json(raw)

    # Step 4 — last resort: extract questions array directly
    if data is None:
        try:
            arr_match = re.search(r'"questions"\s*:\s*(\[.*?\])', raw, re.DOTALL)
            if arr_match:
                q_json = arr_match.group(1)
                q_json = re.sub(r'(\d)"(\s*[,}\]])', r'\1\2', q_json)
                q_json = re.sub(r',\s*]', ']', q_json)
                data   = {"questions": json.loads(q_json)}
        except Exception:
            pass

    if data is None:
        print("[Teacher] ❌ JSON parse failed after all repair attempts.")
        return None

    # ── Handle both array and dict formats ───────────────────
    if isinstance(data, list):
        q_list      = data
        subject_out = subject
    elif isinstance(data, dict):
        q_list      = data.get("questions", [])
        subject_out = data.get("subject", subject)
    else:
        print("[Teacher] ❌ Unexpected JSON structure.")
        return None

    # ── Build Question objects ────────────────────────────────
    questions = []
    seen_ids  = set()

    for i, q in enumerate(q_list):
        qid = q.get("id", i + 1)
        if qid is None or qid in seen_ids:
            continue
        seen_ids.add(qid)

        raw_marks  = int(q.get("marks", 2))
        marks      = 10 if raw_marks >= 8 else 2
        difficulty = normalize_difficulty(q.get("difficulty", "EASY"), marks)
        k_level    = normalize_k_level(q.get("k_level", "K1"), difficulty)
        bloom      = q.get("bloom_level", k_to_bloom(k_level))

        questions.append(Question(
            id          = qid,
            text        = q.get("text", "").strip(),
            marks       = marks,
            difficulty  = difficulty,
            k_level     = k_level,
            bloom_level = bloom,
            unit        = int(q.get("unit", 1)),
        ))

    if not questions:
        print("[Teacher] ❌ No questions extracted from JSON.")
        return None

    # Dedup by ID
    seen = set()
    deduped = []
    for q in questions:
        if q.id not in seen:
            seen.add(q.id)
            deduped.append(q)
    questions = deduped

    total_marks = sum(q.marks for q in questions)
    print(f"[Parser] Extracted {len(questions)} questions. Total marks: {total_marks}")

    return QuestionPaper(
        subject     = subject_out,
        total_marks = total_marks,
        questions   = questions
    )


# ─────────────────────────────────────────────────────────────
# GENERATE — Create a fresh question paper
# ─────────────────────────────────────────────────────────────
def generate_paper(subject, units, total_marks, notes, syllabus="", pyq_questions=[]):

    if units and isinstance(units[0], dict):
        unit_list = "\n".join([f"  - Unit {u['id']}: {u['name']}" for u in units])
        unit_ids = []
        for i, u in enumerate(units):
            try:
                unit_ids.append(int(u.get("id", i + 1)))
            except Exception:
                unit_ids.append(i + 1)
    else:
        unit_list = "\n".join([f"  - Unit {i+1}: {u}" for i, u in enumerate(units)])
        unit_ids = [i + 1 for i, _ in enumerate(units)]

    if not unit_ids:
        unit_ids = [1]

    pyq_block = "\n".join([f"  - {q}" for q in pyq_questions]) if pyq_questions else "None"

    slot_specs = [
        {"marks": 2, "difficulty": "EASY",   "k_level": "K1", "verb": "Define/State/List"},
        {"marks": 2, "difficulty": "EASY",   "k_level": "K1", "verb": "Define/State/List"},
        {"marks": 2, "difficulty": "EASY",   "k_level": "K1", "verb": "Define/State/List"},
        {"marks": 2, "difficulty": "EASY",   "k_level": "K2", "verb": "Explain/Describe"},
        {"marks": 2, "difficulty": "MEDIUM", "k_level": "K2", "verb": "Explain/Describe"},
        {"marks": 2, "difficulty": "MEDIUM", "k_level": "K2", "verb": "Explain/Describe"},
        {"marks": 2, "difficulty": "MEDIUM", "k_level": "K3", "verb": "Apply/Solve/Use"},
        {"marks": 2, "difficulty": "MEDIUM", "k_level": "K3", "verb": "Apply/Solve/Use"},
        {"marks": 2, "difficulty": "HARD",   "k_level": "K4", "verb": "Analyze/Compare"},
        {"marks": 2, "difficulty": "HARD",   "k_level": "K4", "verb": "Differentiate/Discuss"},
        {"marks": 10, "difficulty": "HARD",  "k_level": "K3", "verb": "Write/Implement"},
        {"marks": 10, "difficulty": "HARD",  "k_level": "K4", "verb": "Design/Analyze"},
        {"marks": 10, "difficulty": "MEDIUM", "k_level": "K5", "verb": "Explain in detail/Evaluate"},
    ]

    slot_units = [unit_ids[i % len(unit_ids)] for i in range(13)]

    slot_table_rows = []
    for i, spec in enumerate(slot_specs, start=1):
        slot_table_rows.append(
            f" {i:>2}  | {i:>2} | {spec['marks']:>3}   | {spec['difficulty']:<10} | {spec['k_level']:<7} | {slot_units[i-1]:>4} | {spec['verb']}"
        )
    slot_table = "\n".join(slot_table_rows)

    json_lines = []
    for i, spec in enumerate(slot_specs, start=1):
        comma = "," if i < len(slot_specs) else ""
        json_lines.append(
            f'    {{"id": {i}, "text": "...", "marks": {spec["marks"]}, "difficulty": "{spec["difficulty"]}", "k_level": "{spec["k_level"]}", "unit": {slot_units[i-1]}}}{comma}'
        )
    json_example = "\n".join(json_lines)

    prompt = f"""You are a university question paper setter for {subject}.

UNITS COVERED:
{unit_list}

NOTES SUMMARY:
{notes[:2000]}

PREVIOUS YEAR QUESTIONS (do NOT repeat these):
{pyq_block}

BLOOM'S TAXONOMY K LEVELS:
  K1 = Remembering  → Define, List, State, Name
  K2 = Understanding → Explain, Describe, Summarize
  K3 = Applying     → Write, Implement, Solve, Apply
  K4 = Analyzing    → Analyze, Compare, Differentiate, Discuss
  K5 = Evaluating   → Evaluate, Justify, Assess, Critique

MANDATORY SLOT ASSIGNMENT — fill EXACTLY these 13 slots:

SLOT | ID | MARKS | DIFFICULTY | K LEVEL | UNIT | VERB TO USE
-----|----| ------|------------|---------|------|------------------
{slot_table}

STRICT RULES:
1. Generate EXACTLY 13 questions — no more, no less
2. Every slot MUST use question from the EXACT unit shown
3. Every question MUST test a DIFFERENT concept — no topic repeats
4. K1 = definition/listing only — NO equations, NO "explain how"
5. K3/K4 questions must require application or analysis
6. 10M questions must require at least 8 lines to answer

OUTPUT — return ONLY this JSON, nothing else:
{{
  "questions": [
{json_example}
  ]
}}"""

    text = safe_ollama_chat(TEACHER_MODEL, prompt)
    if not text:
        print("[Teacher] ❌ No response from model.")
        return None

    return parse_questions_response(text.strip(), subject)


# ─────────────────────────────────────────────────────────────
# REVISE — Fix paper based on evaluator feedback
# ─────────────────────────────────────────────────────────────
def revise_paper(current_paper, issues, revision_instructions, score_context=""):

    questions_text = "\n".join([
        f"Q{q.id} [{q.marks}M | {q.difficulty} | K:{q.k_level} | U{q.unit}]: {q.text}"
        for q in current_paper.questions
    ])

    # ── FIX: convert DifficultyIssue objects → strings ───────
    if issues and not isinstance(issues[0], str):
        issues_text = "\n".join([
            f"- {i.persona}: {i.actual_score}% (target {i.target_min}-{i.target_max}%) → {i.verdict}"
            for i in issues
        ])
    else:
        issues_text = "\n".join(issues or [])

    prompt = (
        "You are a university professor REPLACING a bad question paper.\n\n"
        f"CURRENT PAPER (needs fixing):\n{questions_text}\n\n"
        f"STUDENT SCORES:\n{score_context}\n\n"
        f"PROBLEMS:\n{issues_text}\n\n"          # ← use issues_text here
        f"REQUIRED CHANGES:\n{revision_instructions}\n\n"
        "K LEVEL RULES:\n"
        "  K1 → SLOW can answer   | Define/State/List\n"
        "  K2 → SLOW partially    | Explain/Describe\n"
        "  K3 → AVERAGE can answer| Write/Apply/Solve\n"
        "  K4 → AVERAGE partially | Analyze/Compare\n"
        "  K5 → TOPPER only       | Evaluate/Justify\n\n"
        "MANDATORY REPLACEMENT RULES:\n"
        "1. SLOW < 20%  → Replace K4/K5 questions with K1 (Define/State/List)\n"
        "2. SLOW > 35%  → Replace K1 questions with K2/K3\n"
        "3. AVERAGE < 50% → Replace K4 10M with K3 program-writing question\n"
        "4. AVERAGE > 65% → Add K4 analytical questions\n"
        "5. TOPPER < 80%  → Replace K5 with clearer K4 questions\n"
        "6. CHANGE AT LEAST 4 questions — do not just rephrase\n"
        "7. Each changed question must test a COMPLETELY DIFFERENT concept\n\n"
        "STRICT STRUCTURE — EXACTLY 13 questions (10×2M + 3×10M = 50 marks)\n\n"
        'Return ONLY a JSON array:\n'
        '[{"id": 1, "text": "...", "marks": 2, "difficulty": "EASY", "k_level": "K1", "unit": 1, "bloom_level": "Remember"}]'
    )

    text = safe_ollama_chat(TEACHER_MODEL, prompt)
    if not text:
        print("[Teacher Agent] No response. Keeping original.")
        return current_paper

    paper = parse_questions_response(text, current_paper.subject)
    if paper:
        paper.subject = current_paper.subject
        print(f"[Teacher Agent] Revised paper ready. Questions: {len(paper.questions)}")
        return paper

    print("[Teacher Agent] Revision failed. Keeping original.")
    return current_paper



# ─────────────────────────────────────────────────────────────
# PARSE — Read user-uploaded question paper
# ─────────────────────────────────────────────────────────────
def parse_uploaded_paper(content: str) -> QuestionPaper:
    prompt = (
        "You are a university professor. Read this question paper and extract all questions.\n\n"
        f"QUESTION PAPER:\n{content}\n\n"
        "Extract every question and return a JSON array in this exact format:\n"
        '[{"id": 1, "text": "question text", "marks": 2, "difficulty": "EASY", "k_level": "K1", "unit": 1, "bloom_level": "Remember"}]\n\n'
        "Rules:\n"
        "- difficulty: EASY or MEDIUM for 2M, MEDIUM or HARD for 10M\n"
        "- k_level: K1=Define/List, K2=Explain, K3=Apply/Write, K4=Analyze, K5=Evaluate\n"
        "- marks: use the mark value from the paper\n"
        "- unit: guess from topic if not stated (1-5)\n"
        "- bloom_level: Remember, Understand, Apply, Analyze, Evaluate, Create\n"
        "- Return ONLY the JSON array, no explanation"
    )

    text = safe_ollama_chat(PARSER_MODEL, prompt)
    if not text:
        print("[Parser] No response from model.")
        return None

    paper = parse_questions_response(text, "Uploaded Paper")
    if paper:
        print(f"[Parser] Extracted {len(paper.questions)} questions. Total marks: {paper.total_marks}")

    return paper


# ─────────────────────────────────────────────────────────────
# REFILL — Generate replacement questions after rejection
# ─────────────────────────────────────────────────────────────
def refill_questions(subject, notes, syllabus,
                     needed_2m, needed_10m,
                     existing_questions, existing_topics=None):

    existing_text = "\n".join([f"- {q.text}" for q in existing_questions])
    topics_text   = "\n".join([f"- {t}" for t in (existing_topics or [])])

    prompt = (
        "You are a university professor generating REPLACEMENT questions.\n\n"
        f"Subject: {subject}\n"
        f"Notes: {notes[:2000]}\n\n"
        f"ALREADY EXISTING QUESTIONS — DO NOT repeat these topics:\n{existing_text}\n\n"
        f"TOPICS ALREADY COVERED — pick completely different topics:\n{topics_text}\n\n"
        f"Generate EXACTLY:\n"
        f"- {needed_2m} questions worth 2 marks (EASY/K1 or MEDIUM/K2)\n"
        f"- {needed_10m} questions worth 10 marks (MEDIUM/K3 or HARD/K4)\n\n"
        "K LEVELS: K1=Define/List, K2=Explain, K3=Apply/Write, K4=Analyze\n\n"
        "Every question MUST be answerable from the notes.\n\n"
        'Return ONLY a JSON array:\n'
        '[{"id": 99, "text": "...", "marks": 2, "difficulty": "EASY", "k_level": "K1", "unit": 1, "bloom_level": "Remember"}]'
    )

    text = safe_ollama_chat(TEACHER_MODEL, prompt)
    if not text:
        return []

    paper = parse_questions_response(text, subject)
    return paper.questions if paper else []
