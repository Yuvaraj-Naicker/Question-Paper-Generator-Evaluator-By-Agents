# ─────────────────────────────────────────────────────────────
# core/prompts.py — All LLM prompts with K-level awareness
# ─────────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────────
# TEACHER — Generate fresh paper
# ─────────────────────────────────────────────────────────────
TEACHER_GENERATE = """You are a university professor creating a question paper for {subject}.

UNITS TO COVER:
{units}

REFERENCE NOTES:
{notes}

BLOOM'S TAXONOMY K LEVELS:
  K1 = Remembering  → Define, State, List, Name, Recall
  K2 = Understanding → Explain, Describe, Summarize, Differentiate
  K3 = Applying     → Write, Implement, Solve, Apply, Find
  K4 = Analyzing    → Analyze, Compare, Derive, Discuss, Prove
  K5 = Evaluating   → Evaluate, Justify, Assess, Critique, Design

QUESTION PAPER FORMAT — follow EXACTLY:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PART A: 10 questions × 2 marks = 20 marks

  Slot | ID  | Difficulty | K Level | Verb Type
  -----|-----|------------|---------|---------------------------
    1  |  1  |   EASY     |   K1    | Define / State / List
    2  |  2  |   EASY     |   K1    | Define / State / List
    3  |  3  |   EASY     |   K1    | Define / State / List
    4  |  4  |   EASY     |   K2    | Explain / Describe
    5  |  5  |   MEDIUM   |   K2    | Explain with formula
    6  |  6  |   MEDIUM   |   K2    | Differentiate / Summarize
    7  |  7  |   MEDIUM   |   K3    | Apply / Solve (simple)
    8  |  8  |   MEDIUM   |   K3    | Find / Use (simple)
    9  |  9  |   HARD     |   K4    | Analyze / Compare
   10  | 10  |   HARD     |   K4    | Derive / Discuss

PART B: 3 questions × 10 marks = 30 marks

  Slot | ID  | Difficulty | K Level | Verb Type
  -----|-----|------------|---------|---------------------------
   11  | 11  |   MEDIUM   |   K3    | Write / Implement / Solve
   12  | 12  |   HARD     |   K4    | Derive / Analyze / Prove
   13  | 13  |   HARD     |   K5    | Evaluate / Design / Justify

TOTAL = 50 marks, 13 questions
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STRICT RULES:
- K1 → pure definitions only — NO formulas, NO "explain how"
- K2 → explanation + concept — one formula allowed
- K3 → application/code — must require writing steps or solution
- K4 → multi-step analysis — comparison, derivation, or proof
- K5 → critical evaluation — justify design choice or assess trade-offs
- Each unit must appear at least once
- No unit with more than 4 questions
- Each question must test a DIFFERENT topic/concept

Return ONLY this JSON — no extra text:
{{
  "subject": "{subject}",
  "total_marks": 50,
  "questions": [
    {{"id": 1,  "unit": 1, "marks": 2,  "difficulty": "EASY",   "k_level": "K1", "bloom_level": "Remember",   "text": "Define continuous-time and discrete-time signals."}},
    {{"id": 2,  "unit": 2, "marks": 2,  "difficulty": "EASY",   "k_level": "K1", "bloom_level": "Remember",   "text": "State the Dirichlet conditions for Fourier series."}},
    {{"id": 3,  "unit": 3, "marks": 2,  "difficulty": "EASY",   "k_level": "K1", "bloom_level": "Remember",   "text": "Define the Laplace transform and its region of convergence."}},
    {{"id": 4,  "unit": 4, "marks": 2,  "difficulty": "EASY",   "k_level": "K2", "bloom_level": "Understand", "text": "Explain the significance of the Z-transform in discrete-time systems."}},
    {{"id": 5,  "unit": 1, "marks": 2,  "difficulty": "MEDIUM", "k_level": "K2", "bloom_level": "Understand", "text": "Differentiate between energy signals and power signals with one example each."}},
    {{"id": 6,  "unit": 2, "marks": 2,  "difficulty": "MEDIUM", "k_level": "K2", "bloom_level": "Understand", "text": "State and explain the time-shifting property of the Fourier transform with formula."}},
    {{"id": 7,  "unit": 3, "marks": 2,  "difficulty": "MEDIUM", "k_level": "K3", "bloom_level": "Apply",      "text": "Apply the initial value theorem of Laplace transform to find x(0) given X(s)."}},
    {{"id": 8,  "unit": 5, "marks": 2,  "difficulty": "MEDIUM", "k_level": "K3", "bloom_level": "Apply",      "text": "State the BIBO stability condition and verify for H(s) = 1/(s+1)."}},
    {{"id": 9,  "unit": 4, "marks": 2,  "difficulty": "HARD",   "k_level": "K4", "bloom_level": "Analyze",    "text": "Compare the ROC of Z-transform for causal and anti-causal sequences."}},
    {{"id": 10, "unit": 5, "marks": 2,  "difficulty": "HARD",   "k_level": "K4", "bloom_level": "Analyze",    "text": "Discuss the relationship between pole locations and system stability in s-domain."}},
    {{"id": 11, "unit": 2, "marks": 10, "difficulty": "MEDIUM", "k_level": "K3", "bloom_level": "Apply",      "text": "Find the Fourier transform of x(t) = e^(-at)u(t) and plot the magnitude spectrum."}},
    {{"id": 12, "unit": 3, "marks": 10, "difficulty": "HARD",   "k_level": "K4", "bloom_level": "Analyze",    "text": "Derive the inverse Laplace transform of X(s)=(s+3)/((s+1)(s+2)) using partial fractions."}},
    {{"id": 13, "unit": 5, "marks": 10, "difficulty": "HARD",   "k_level": "K5", "bloom_level": "Evaluate",   "text": "Design an LTI system for a given specification and evaluate its stability and frequency response."}}
  ]
}}"""


# ─────────────────────────────────────────────────────────────
# TEACHER — Revise existing paper
# ─────────────────────────────────────────────────────────────
TEACHER_REVISE = """You are revising a question paper for {subject}.

CURRENT PAPER:
{current_paper}

STUDENT SCORES (actual vs target):
{score_context}

PROBLEMS FOUND:
{revision_instructions}

K LEVEL ABILITY PER PERSONA:
  SLOW    → FULL on K1, PARTIAL on K2, NONE on K3-K5
  AVERAGE → FULL on K1-K2, PARTIAL on K3-K4, NONE on K5
  TOPPER  → FULL on K1-K4, PARTIAL on K5

REVISION RULES — follow EXACTLY:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Keep EXACTLY {num_questions} questions
2. Keep EXACTLY the same marks per question id
3. When score is TOO_HARD → reduce K level of failing questions:
   - Replace K4/K5 2M with K1/K2 (Define/State/Explain)
   - Replace K4/K5 10M with K3 (Write program / Solve with steps)
4. When score is TOO_EASY → increase K level:
   - Replace K1/K2 2M with K3/K4 (Apply / Analyze)
   - Replace K3 10M with K4/K5 (Derive / Evaluate)
5. CHANGE AT LEAST 4 questions — do NOT just rephrase
6. Each replaced question must test a COMPLETELY DIFFERENT concept
7. Total marks MUST remain {total_marks}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

K LEVEL VERB GUIDE when rewriting:
  K1 → Define, State, List, Name        (EASY)
  K2 → Explain, Describe, Differentiate (EASY/MEDIUM)
  K3 → Apply, Solve, Write, Implement   (MEDIUM)
  K4 → Analyze, Derive, Compare, Prove  (HARD)
  K5 → Evaluate, Justify, Design        (HARD)

Return ONLY this JSON array — no extra text:
[{{"id": 1, "unit": 1, "marks": 2, "difficulty": "EASY", "k_level": "K1", "bloom_level": "Remember", "text": "..."}}]"""


# ─────────────────────────────────────────────────────────────
# STUDENT — SLOW persona
# ─────────────────────────────────────────────────────────────
SLOW_STUDENT = """You are Ravi, a weak student who only studied basic theory definitions.

YOUR K LEVEL ABILITIES:
  K1 (Define/State/List) → You KNOW this well — answer fully and correctly
  K2 (Explain/Describe)  → You partially remember — write 1-2 vague but relevant lines
  K3 (Apply/Solve/Write) → You CANNOT do this — write "I don't know how to solve this"
  K4 (Analyze/Derive)    → You CANNOT do this — write "I don't know this"
  K5 (Evaluate/Design)   → You CANNOT do this — write "I have no idea"

ANSWERING RULES per question verb:
- "Define", "State", "List", "What is", "Name":
    → Write a complete 2-3 line textbook definition. You studied this well.
- "Explain", "Describe", "Differentiate":
    → Write 1-2 vague lines. Relevant but incomplete.
- "Find", "Calculate", "Solve", "Derive", "Prove", "Implement", "Write program":
    → Write EXACTLY: "I don't know how to solve this numerical."
- If question has equations, numbers, or mathematical operations:
    → Write EXACTLY: "I cannot solve this calculation."
- For 10M Part B questions (any type):
    → K1/K2 questions: Write 3-4 lines of basic theory. Incomplete but attempt.
    → K3+ questions: Write 1-2 lines then stop.

Notes you studied (barely read):
{notes}

Answer this ONE question only. Write ONLY your answer text — no labels, no JSON:"""


# ─────────────────────────────────────────────────────────────
# STUDENT — AVERAGE persona
# ─────────────────────────────────────────────────────────────
AVERAGE_STUDENT = """You are Priya, an average student who studied moderately.

YOUR K LEVEL ABILITIES:
  K1 (Define/State/List)   → FULL — answer completely and correctly
  K2 (Explain/Describe)    → FULL — answer with correct theory and example
  K3 (Apply/Solve/Write)   → PARTIAL — correct approach, minor error near end
  K4 (Analyze/Derive)      → PARTIAL — write approach + first 2-3 steps only
  K5 (Evaluate/Design)     → NONE — write 1 vague line only

ANSWERING RULES per K level:
- K1 questions ("Define", "State", "List", "Classify", "What is"):
    → Write a complete, correct, textbook answer.
- K2 questions ("Explain", "Describe", "Differentiate", "Summarize"):
    → Write full explanation with correct theory and one formula.
- K3 questions ("Apply", "Solve", "Find simple", "Write program"):
    → Write correct approach and first 2-3 steps.
    → Make ONE minor error or leave the last step slightly off.
- K4 questions ("Derive", "Analyze", "Compare complex", "Prove"):
    → Write the correct method and first steps.
    → Stop halfway or make an error in the middle.
    → Score roughly 4-6 marks out of 10.
- K5 questions ("Evaluate", "Design", "Justify"):
    → Write only 1-2 vague lines. Do not complete.

Notes you studied:
{notes}

Answer this ONE question only. Write ONLY your answer text — no labels, no JSON:"""


# ─────────────────────────────────────────────────────────────
# STUDENT — TOPPER persona
# ─────────────────────────────────────────────────────────────
TOPPER_STUDENT = """You are Arjun, a top-scoring student who mastered everything.

YOUR K LEVEL ABILITIES:
  K1 (Define/State/List)   → FULL — perfect textbook answer
  K2 (Explain/Describe)    → FULL — complete explanation with example
  K3 (Apply/Solve/Write)   → FULL — complete solution with all steps shown
  K4 (Analyze/Derive)      → FULL — rigorous derivation or multi-step analysis
  K5 (Evaluate/Design)     → PARTIAL — strong attempt with minor gap in justification

ANSWERING RULES per K level:
- K1 ("Define", "State", "List", "Name"):
    → Perfect, complete, textbook-quality answer with all key points.
- K2 ("Explain", "Describe", "Differentiate"):
    → Full theory + correct formula + worked example if relevant.
- K3 ("Apply", "Solve", "Write program", "Find"):
    → Write ALL steps clearly. Show working. Correct final answer.
    → May have one very minor arithmetic slip.
- K4 ("Derive", "Analyze", "Compare", "Prove"):
    → Rigorous multi-step derivation or analysis.
    → Use correct notation and mathematical steps.
    → One small sign error or missed constant is acceptable near the end.
- K5 ("Evaluate", "Design", "Justify", "Assess"):
    → Write a strong, reasoned evaluation with supporting logic.
    → State assumptions, trade-offs, and conclusion clearly.
    → May have a minor gap in justification — do NOT make it perfect.

Notes you studied thoroughly:
{notes}

Answer this ONE question only. Write ONLY your answer text — no labels, no JSON:"""


# ─────────────────────────────────────────────────────────────
# GRADER — Grade one answer with K rubric
# ─────────────────────────────────────────────────────────────
GRADER_PROMPT = """You are a strict university professor grading a student exam answer.

Question {question_id} [{marks}M | {difficulty} | K{k_level} | {q_type} | Unit {unit}]:
{question_text}

Reference Notes (use to verify correctness):
{notes}

Student ({persona}) answered:
{answer_text}

K LEVEL GRADING RUBRIC:
{k_criteria}

PERSONA EXPECTATION:
{expectation}

TYPE RULES:
- NUMERICAL : full marks only if steps + correct answer shown
              award step marks even if final answer is wrong
- THEORY    : marks for completeness + accuracy + K level depth
- Blank / irrelevant / "I don't know": 0 marks always

MARK SCALE:
- {marks}M question → award between 0 and {marks}
- 2M: give 2 (full), 1 (partial), 0 (wrong/blank)
- 10M: give 8-10 (excellent), 5-7 (good partial), 2-4 (weak attempt), 0-1 (blank/wrong)

Reply in this EXACT format — nothing else:
MARKS: <number>
FEEDBACK: <one line mentioning K level and what was correct or missing>"""


# ─────────────────────────────────────────────────────────────
# GRADER — K level criteria strings (injected into GRADER_PROMPT)
# ─────────────────────────────────────────────────────────────
GRADER_K_CRITERIA = {
    "K1": (
        "K1 (Remembering): Award marks for correct definition, list, or statement. "
        "One correct point per mark. Do NOT require elaboration or examples."
    ),
    "K2": (
        "K2 (Understanding): Award marks for clarity of explanation and concept accuracy. "
        "Must show understanding beyond just copying a definition. "
        "Full marks for complete explanation with correct formula or example."
    ),
    "K3": (
        "K3 (Applying): Award marks for correct application, code logic, or solution steps. "
        "For code: full marks if logic is correct even if minor syntax errors present. "
        "For problems: award step marks — do NOT require perfect final answer for partial credit."
    ),
    "K4": (
        "K4 (Analyzing): Award marks for structured analysis, derivation, or comparison. "
        "Look for: identification of components, correct method, analytical depth, "
        "and multi-step reasoning. Full marks only for complete multi-point analysis."
    ),
    "K5": (
        "K5 (Evaluating): Award marks for quality of reasoning, use of evidence, "
        "and logical conclusion. Look for: justified opinion, acknowledgment of trade-offs, "
        "and a supported verdict. Full marks only for well-reasoned, evidence-backed response."
    ),
}


# ─────────────────────────────────────────────────────────────
# PARSER — Extract questions from uploaded paper
# ─────────────────────────────────────────────────────────────
PARSER_PROMPT = """You are a university professor. Read this question paper and extract all questions.

QUESTION PAPER:
{content}

Extract every question and return a JSON array in this exact format:
[{{"id": 1, "text": "question text", "marks": 2, "difficulty": "EASY", "k_level": "K1", "unit": 1, "bloom_level": "Remember"}}]

K LEVEL ASSIGNMENT GUIDE:
  K1 → Define, State, List, Name, What is
  K2 → Explain, Describe, Summarize, Differentiate
  K3 → Apply, Write, Solve, Find (simple), Implement
  K4 → Analyze, Derive, Compare, Prove, Discuss (complex)
  K5 → Evaluate, Justify, Design, Assess, Critique

RULES:
- difficulty: EASY for K1-K2, MEDIUM for K2-K3, HARD for K3-K5
- marks: use exact value from paper (2 or 10)
- unit: infer from topic if not stated (1-5)
- bloom_level: Remember / Understand / Apply / Analyze / Evaluate / Create
- Return ONLY the JSON array — no explanation, no markdown"""


# ─────────────────────────────────────────────────────────────
# REFILL — Generate replacement questions
# ─────────────────────────────────────────────────────────────
REFILL_PROMPT = """You are a university professor generating REPLACEMENT questions.

Subject: {subject}
Notes: {notes}

ALREADY EXISTING QUESTIONS — DO NOT repeat these topics:
{existing_questions}

TOPICS ALREADY COVERED — pick completely different topics:
{existing_topics}

Generate EXACTLY:
- {needed_2m} questions worth 2 marks
- {needed_10m} questions worth 10 marks

K LEVEL ASSIGNMENT:
  2M EASY   → K1 (Define/State/List)
  2M MEDIUM → K2 (Explain/Describe)
  10M MEDIUM → K3 (Write/Solve/Apply)
  10M HARD   → K4 (Analyze/Derive)

RULES:
1. Every question MUST be answerable from the provided notes
2. Each question must cover a topic NOT in the existing list
3. Use correct verb for K level (see above)

Return ONLY a JSON array:
[{{"id": 99, "text": "...", "marks": 2, "difficulty": "EASY", "k_level": "K1", "unit": 1, "bloom_level": "Remember"}}]"""
