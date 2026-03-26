import json
from core.state import PipelineState
from agents.teacher_agent import generate_paper, revise_paper
from agents.student_agent import simulate_student
from agents.grader_agent import grade_student
from agents.evaluator_agent import evaluate_difficulty
from core.schemas import PERSONA_K_ABILITY, K_LEVEL_META


MAX_ITERATIONS = 5

TARGET_2M  = 10
TARGET_10M = 3


# ─────────────────────────────────────────────────────────────
# HELPER — Verify K level slot coverage after generation
# ─────────────────────────────────────────────────────────────
def audit_k_levels(paper) -> dict:
    """Return K level distribution dict AND print it."""
    if not paper:
        return {}

    k_2m  = {}
    k_10m = {}

    for q in paper.questions:
        k = getattr(q, 'k_level', 'K1')
        if q.marks == 2:
            k_2m[k]  = k_2m.get(k, 0)  + 1
        else:
            k_10m[k] = k_10m.get(k, 0) + 1

    audit = {"2M": dict(sorted(k_2m.items())),
             "10M": dict(sorted(k_10m.items()))}

    print(f"  [K Audit] 2M  → {audit['2M']}")
    print(f"  [K Audit] 10M → {audit['10M']}")
    return audit

# ─────────────────────────────────────────────────────────────
# HELPER — Deduplicate and enforce paper structure
# ─────────────────────────────────────────────────────────────
def extract_core_topic(text: str) -> str:
    stopwords = {"define", "list", "state", "explain", "describe",
                 "what", "how", "why", "discuss", "write", "the",
                 "a", "an", "of", "in", "and", "is", "are"}
    words    = text.lower().split()
    keywords = [w for w in words if w not in stopwords and len(w) > 3]
    return " ".join(keywords[:3])


def dedup_and_enforce(questions: list) -> list:
    """Remove duplicates then trim to 10×2M + 3×10M."""

    # Step 1: Text dedup
    seen_texts = set()
    unique     = []
    for q in questions:
        key = q.text.strip().lower()[:50]
        if key not in seen_texts:
            seen_texts.add(key)
            unique.append(q)

    # Step 2: Topic dedup
    seen_topics  = set()
    topic_deduped = []
    for q in unique:
        topic = extract_core_topic(q.text)
        if topic not in seen_topics:
            seen_topics.add(topic)
            topic_deduped.append(q)
        else:
            print(f"  [Pipeline] ⚠️  Dropped duplicate topic: '{q.text}'")

    # Step 3: Trim to target structure
    part_a = [q for q in topic_deduped if q.marks == 2][:TARGET_2M]
    part_b = [q for q in topic_deduped if q.marks == 10][:TARGET_10M]
    enforced = part_a + part_b

    # Step 4: Re-assign clean sequential IDs
    for idx, q in enumerate(enforced, start=1):
        q.id = idx

    return enforced


# ─────────────────────────────────────────────────────────────
# NODE — Teacher generates or revises paper
# ─────────────────────────────────────────────────────────────
def teacher_node(state: PipelineState) -> dict:
    from agents.pyq_agent import extract_pyq_questions
    from agents.validator_agent import validate_questions_against_notes
    from agents.teacher_agent import refill_questions

    if state["iteration"] == 0:

        # ── Extract PYQ to avoid repetition ──────────────────
        pyq_questions = []
        if state.get("pyq"):
            pyq_questions = extract_pyq_questions(state["pyq"], count=3)

        # ── Generate fresh paper ──────────────────────────────
        paper = generate_paper(
            subject=state["subject"],
            units=state["units"],
            total_marks=state["total_marks"],
            notes=state["notes"],
            syllabus=state.get("syllabus", ""),
            pyq_questions=pyq_questions
        )

        if paper and state.get("notes"):

            # Step 1: Validate questions against notes
            valid_qs        = validate_questions_against_notes(
                                  paper.questions, state["notes"])
            paper.questions = valid_qs

            # Step 2: Refill missing slots
            part_a   = [q for q in paper.questions if q.marks == 2]
            part_b   = [q for q in paper.questions if q.marks == 10]
            needed_a = max(0, TARGET_2M  - len(part_a))
            needed_b = max(0, TARGET_10M - len(part_b))

            if needed_a == 0 and needed_b == 0:
                print("[Pipeline] ✅ No refill needed.")
            else:
                print(f"[Pipeline] Refilling — need {needed_a}×2M and {needed_b}×10M...")
                existing_topics = [q.text for q in paper.questions]
                extra = refill_questions(
                    subject=state["subject"],
                    notes=state["notes"],
                    syllabus=state.get("syllabus", ""),
                    needed_2m=needed_a,
                    needed_10m=needed_b,
                    existing_questions=paper.questions,
                    existing_topics=existing_topics
                )
                if extra:
                    paper.questions = paper.questions + extra
                    print(f"[Pipeline] Refilled — total: {len(paper.questions)} questions")

            # Step 3: Dedup + enforce structure
            enforced        = dedup_and_enforce(paper.questions)
            paper.questions = enforced
            paper.total_marks = sum(q.marks for q in enforced)

            part_a_c = len([q for q in enforced if q.marks == 2])
            part_b_c = len([q for q in enforced if q.marks == 10])
            print(f"[Pipeline] Final paper: {part_a_c}×2M + {part_b_c}×10M = {paper.total_marks}M")

    else:
        # ── Revision pass ─────────────────────────────────────
        score_context = ""
        if state.get("student_results"):
            for r in state["student_results"]:
                # Show K-level ability vs actual score for smarter revision
                ability = PERSONA_K_ABILITY.get(r.persona, {})
                can_do  = [k for k, v in ability.items() if v in ("FULL", "PARTIAL")]
                score_context += (
                    f"  {r.persona}: {r.percent_score}% "
                    f"(K-ability: {can_do})\n"
                )

        evaluation    = state["evaluation"]
        all_issues    = getattr(evaluation, "issues", []) or []
        failed_issues = [i for i in all_issues if i.verdict != "OK"]   # ← ADD THIS

        paper = revise_paper(
            current_paper         = state["paper"],
            issues                = failed_issues,                        # ← CHANGE THIS
            revision_instructions = getattr(evaluation, "revision_instructions", ""),
            score_context         = score_context
        )

        # Enforce structure after revision
        if paper:
            enforced        = dedup_and_enforce(paper.questions)
            paper.questions = enforced
            paper.total_marks = sum(q.marks for q in enforced)

            part_a_c = len([q for q in enforced if q.marks == 2])
            part_b_c = len([q for q in enforced if q.marks == 10])
            print(f"[Pipeline] Revised paper: {part_a_c}×2M + {part_b_c}×10M = {paper.total_marks}M")

    if not paper or not paper.questions:
        print("[Pipeline] ❌ Paper generation failed — paper is None or empty!")
        raise ValueError("Paper generation failed. Check teacher_agent logs above.")

    # ── K level audit every iteration ────────────────────────
    audit = audit_k_levels(paper)

    # Persist K audit into state for UI / export
    history = state.get("k_history") or []
    history.append({"iteration": state["iteration"], "audit": audit})

    return {
        "paper":     paper,
        "k_audit":   audit,
        "k_history": history
    }


# ─────────────────────────────────────────────────────────────
# NODE — Students write the exam
# ─────────────────────────────────────────────────────────────
def students_node(state: PipelineState) -> dict:
    print(f"\n--- Students Writing Exam ---")

    if not state.get("paper") or not state["paper"].questions:
        print("[Pipeline] ❌ Skipping students — paper is None!")
        return {"student_results": []}

    results = []
    for persona in ["SLOW", "AVERAGE", "TOPPER"]:
        sheet  = simulate_student(persona, state["paper"], state["notes"])
        result = grade_student(sheet, state["paper"], state["notes"])
        results.append(result)

    return {"student_results": results}


# ─────────────────────────────────────────────────────────────
# NODE — Evaluator checks balance
# ─────────────────────────────────────────────────────────────
def evaluator_node(state: PipelineState) -> dict:
    print(f"\n--- Evaluator Checking Balance ---")

    evaluation    = evaluate_difficulty(
        results=state["student_results"],
        paper=state["paper"]
    )
    current_score = compute_balance_score(state["student_results"])
    best_score    = compute_balance_score(state.get("best_results") or [])

    if current_score > best_score:
        print(f"  [Pipeline] 🏆 New best paper (score: {current_score:.1f})")
        return {
            "evaluation":   evaluation,
            "best_paper":   state["paper"],
            "best_results": state["student_results"]
        }

    return {"evaluation": evaluation}


# ─────────────────────────────────────────────────────────────
# HELPER — Balance score (lower distance from target = better)
# ─────────────────────────────────────────────────────────────
def compute_balance_score(results: list) -> float:
    if not results:
        return 0.0

    TARGET_CENTERS = {
        "SLOW":    27.5,
        "AVERAGE": 57.5,
        "TOPPER":  87.5,
    }

    total_distance = 0.0
    for r in results:
        center = TARGET_CENTERS.get(r.persona, 50.0)
        score  = min(r.percent_score, 100.0)
        total_distance += abs(score - center)

    return 1000.0 - total_distance


# ─────────────────────────────────────────────────────────────
# ROUTING — Continue or stop iterations
# ─────────────────────────────────────────────────────────────
def should_continue(state: PipelineState) -> str:
    if state["evaluation"].decision == "ACCEPT":
        return "end"
    if state["iteration"] >= MAX_ITERATIONS:
        print(f"\n[Pipeline] Max iterations ({MAX_ITERATIONS}) reached. Using best paper.")
        if state.get("best_paper"):
            state["paper"]           = state["best_paper"]
            state["student_results"] = state["best_results"]
        return "end"
    return "revise"


# ─────────────────────────────────────────────────────────────
# GRAPH — LangGraph compile (optional — use run_pipeline instead)
# ─────────────────────────────────────────────────────────────
def build_graph():
    from langgraph.graph import StateGraph, END

    graph = StateGraph(PipelineState)
    graph.add_node("teacher",   teacher_node)
    graph.add_node("students",  students_node)
    graph.add_node("evaluator", evaluator_node)
    graph.set_entry_point("teacher")
    graph.add_edge("teacher",   "students")
    graph.add_edge("students",  "evaluator")
    graph.add_conditional_edges(
        "evaluator",
        should_continue,
        {"end": END, "revise": "teacher"}
    )
    return graph.compile()


# ─────────────────────────────────────────────────────────────
# MAIN ENTRY — Run full pipeline loop
# ─────────────────────────────────────────────────────────────
def run_pipeline(subject, units, total_marks, notes,
                 syllabus="", pyq="",
                 on_iteration_end=None,
                 resume_state=None) -> dict:       # ← ADD

    if resume_state:
        state   = resume_state.copy()
        start_i = state["iteration"] + 1           # next iteration
    else:
        state = {
            "subject": subject, "units": units,
            "total_marks": total_marks, "notes": notes,
            "syllabus": syllabus, "pyq": pyq,
            "paper": None, "student_results": [],
            "evaluation": None, "iteration": 0,
            "best_paper": None, "best_results": [],
            "logs": []
        }
        start_i = 0

    for i in range(start_i, MAX_ITERATIONS + 1):
        state["iteration"] = i

        print(f"\n{'='*55}")
        label = "Teacher Generating Paper" if i == 0 else f"Teacher Revising (Iteration {i})"
        print(f"ITERATION {i+1} — {label}")
        print(f"{'='*55}")

        state.update(teacher_node(state))
        display_paper_preview(state["paper"])
        state.update(students_node(state))
        state.update(evaluator_node(state))

        # ── Auto-stop if accepted ─────────────────────────────
        if should_continue(state) == "end":
            break

        # ── Ask user before next revision ────────────────────
        best_score = compute_balance_score(state.get("best_results") or [])
        print(f"\n  ⚠️  Paper not fully balanced yet.")
        print(f"  Best score so far: {best_score:.1f}/1000")
        print(f"  Iterations used  : {i + 1}/{MAX_ITERATIONS}")

        if on_iteration_end:
            # ── Streamlit mode: hand control back to UI ───────
            should_stop = on_iteration_end(state, i)
            if should_stop:
                print("\n  🛑 Stopped by user — using best paper so far.")
                if state.get("best_paper"):
                    state["paper"]           = state["best_paper"]
                    state["student_results"] = state["best_results"]
                break
        else:
            # ── CLI mode: use input() as before ───────────────
            print(f"\n  Options:")
            print(f"    [1] Continue to Iteration {i + 2} — auto revise")
            print(f"    [2] Stop here   — use best paper so far")
            choice = input("\n  Your choice (1 or 2): ").strip()
            if choice == "2":
                print("\n  🛑 Stopped by user — using best paper so far.")
                if state.get("best_paper"):
                    state["paper"]           = state["best_paper"]
                    state["student_results"] = state["best_results"]
                break

    return state



# ─────────────────────────────────────────────────────────────
# DISPLAY — Pretty print paper with K level
# ─────────────────────────────────────────────────────────────
def display_paper_preview(paper):
    if not paper:
        return

    print(f"\n📄 Paper Preview — {paper.subject} ({paper.total_marks}M):")
    print(f"  {'ID':<4} {'Marks':<6} {'Diff':<8} {'K':<4} {'Unit':<6} Question")
    print(f"  {'-'*70}")

    for q in paper.questions:
        k     = getattr(q, 'k_level', 'K1')
        text  = q.text[:55] + "..." if len(q.text) > 55 else q.text
        print(f"  Q{q.id:<3} {q.marks}M     {q.difficulty:<8} {k:<4} U{q.unit:<5} {text}")
