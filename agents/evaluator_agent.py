from core.schemas import StudentResult, EvaluationResult, DifficultyIssue, PERSONA_K_ABILITY
from typing import List


# ─────────────────────────────────────────────────────────────
# TARGET SCORE BANDS per persona
# ─────────────────────────────────────────────────────────────
TARGET_RANGES = {
    "SLOW":    (20, 35),
    "AVERAGE": (50, 65),
    "TOPPER":  (80, 95),
}


# ─────────────────────────────────────────────────────────────
# K LEVEL DISTRIBUTION — what a balanced paper should have
# ─────────────────────────────────────────────────────────────
EXPECTED_K_DISTRIBUTION = {
    "2M":  {"K1": 3, "K2": 3, "K3": 2, "K4": 2, "K5": 0},
    "10M": {"K1": 0, "K2": 0, "K3": 1, "K4": 1, "K5": 1},
}


# ─────────────────────────────────────────────────────────────
# HELPER — Check K level distribution in paper
# ─────────────────────────────────────────────────────────────
def check_k_distribution(paper) -> list:
    issues = []
    if not paper:
        return issues

    q2m  = [q for q in paper.questions if q.marks == 2]
    q10m = [q for q in paper.questions if q.marks == 10]

    k_count_2m  = {}
    k_count_10m = {}

    for q in q2m:
        k = getattr(q, 'k_level', 'K1')
        k_count_2m[k] = k_count_2m.get(k, 0) + 1

    for q in q10m:
        k = getattr(q, 'k_level', 'K1')
        k_count_10m[k] = k_count_10m.get(k, 0) + 1

    for k, expected in EXPECTED_K_DISTRIBUTION["2M"].items():
        actual = k_count_2m.get(k, 0)
        if abs(actual - expected) > 1:
            issues.append(
                f"2M questions: expected {expected}×{k}, got {actual}×{k}."
            )

    for k in ["K3", "K4"]:
        if k_count_10m.get(k, 0) == 0:
            issues.append(
                f"10M questions missing {k} — add application/analysis question."
            )

    high_k_10m = sum(k_count_10m.get(k, 0) for k in ["K3", "K4", "K5"])
    if high_k_10m == 0:
        issues.append("All 10M questions are K1/K2 — add at least one K3/K4 question.")

    return issues


# ─────────────────────────────────────────────────────────────
# HELPER — Check unit coverage and structural quality
# ─────────────────────────────────────────────────────────────
def check_paper_quality(paper, check_units: bool = True) -> list:   # ← FIX 1: added param
    quality_issues = []
    if not paper:
        return quality_issues

    covered_units = {q.unit for q in paper.questions}

    # ── Unit coverage — only when check_units=True ────────────
    if check_units:                                                  # ← FIX 2: wrap in if
        max_unit  = max(covered_units) if covered_units else 0
        all_units = set(range(1, max_unit + 1))
        missing   = all_units - covered_units
        if missing:
            missing_str = ", ".join(str(u) for u in sorted(missing))
            quality_issues.append(
                f"Units {missing_str} not covered — add questions from these units."
            )

    # ── Part B units must be distinct ────────────────────────
    part_b       = [q for q in paper.questions if q.marks == 10]
    part_b_units = [q.unit for q in part_b]
    if len(part_b_units) != len(set(part_b_units)):
        quality_issues.append(
            "Part B has duplicate units — spread 10M questions across different units."
        )

    # ── Bloom's level coverage ────────────────────────────────
    bloom_levels  = {q.bloom_level for q in paper.questions}
    required      = {"Remember", "Understand", "Apply", "Analyze"}
    missing_bloom = required - bloom_levels
    if missing_bloom:
        missing_str = ", ".join(sorted(missing_bloom))
        quality_issues.append(f"Missing Bloom's levels: {missing_str}.")

    # ── K level structural check ──────────────────────────────
    k_issues = check_k_distribution(paper)
    quality_issues.extend(k_issues)

    return quality_issues


# ─────────────────────────────────────────────────────────────
# HELPER — Build K-aware revision instructions
# ─────────────────────────────────────────────────────────────
def build_instructions(issues: list, results: dict) -> str:
    instructions = []

    for issue in issues:
        persona = issue.persona
        score   = issue.actual_score
        lo, hi  = issue.target_min, issue.target_max
        verdict = issue.verdict
        gap      = abs(score - (lo if verdict == "TOO_HARD" else hi))
        severity = "significantly" if gap > 15 else "slightly"

        ability = PERSONA_K_ABILITY.get(persona, {})
        can_do  = [k for k, v in ability.items() if v in ("FULL", "PARTIAL")]
        cannot  = [k for k, v in ability.items() if v == "NONE"]

        if persona == "SLOW":
            if verdict == "TOO_HARD":
                instructions.append(
                    f"SLOW scored {score}% — {severity} below target {lo}-{hi}%. "
                    f"SLOW can only handle {can_do} questions. "
                    f"ACTION: Replace ALL K4/K5 2M questions with K1 (Define/State/List). "
                    f"Replace Q9 and Q10 with pure K1 EASY questions — no equations, no analysis. "
                    f"Simplify 1 MEDIUM 2M to K1 EASY. CHANGE AT LEAST 3 questions."
                )
            elif verdict == "TOO_EASY":
                instructions.append(
                    f"SLOW scored {score}% — {severity} above target {lo}-{hi}%. "
                    f"ACTION: Replace 2 K1 EASY 2M questions with K2 MEDIUM ones. "
                    f"K2 questions must require brief explanation — not just definition recall. "
                    f"CHANGE AT LEAST 2 questions."
                )

        elif persona == "AVERAGE":
            if verdict == "TOO_HARD":
                instructions.append(
                    f"AVERAGE scored {score}% — {severity} below target {lo}-{hi}%. "
                    f"AVERAGE can handle up to {can_do}. Cannot handle {cannot}. "
                    f"ACTION: Replace the K4/K5 10M question (Q12 or Q13) with a K3 "
                    f"program-writing question with clear defined steps. "
                    f"Simplify K4 2M questions — reduce to K2/K3. CHANGE AT LEAST 2 questions."
                )
            elif verdict == "TOO_EASY":
                instructions.append(
                    f"AVERAGE scored {score}% — {severity} above target {lo}-{hi}%. "
                    f"ACTION: Upgrade Q11 or Q12 (10M) to K4 — add multi-step analysis or derivation. "
                    f"Replace 1 K2 2M question with a K4 analytical question. "
                    f"CHANGE AT LEAST 2 questions."
                )

        elif persona == "TOPPER":
            if verdict == "TOO_HARD":
                instructions.append(
                    f"TOPPER scored {score}% — {severity} below target {lo}-{hi}%. "
                    f"ACTION: Replace the most complex K5 10M question (Q12 or Q13) with a "
                    f"structured K4 problem that has defined steps. "
                    f"K4 HARD 2M should need only single-step analysis — not multi-step. "
                    f"CHANGE AT LEAST 2 questions."
                )
            elif verdict == "TOO_EASY":
                instructions.append(
                    f"TOPPER scored {score}% — {severity} above target {lo}-{hi}%. "
                    f"ACTION: Upgrade Q12 and Q13 (10M) to K5 — add proof or algorithm design task. "
                    f"Replace 1 K3 2M question with a K5 evaluation/critique question. "
                    f"CHANGE AT LEAST 2 questions."
                )

    instructions.append(
        "GLOBAL RULE: MUST change at least 4 questions. "
        "Do NOT rephrase existing questions. "
        "Each replacement must test a COMPLETELY DIFFERENT concept. "
        "Maintain slot structure: 10×2M + 3×10M = 50 marks."
    )

    return " | ".join(instructions)


# ─────────────────────────────────────────────────────────────
# MAIN — Evaluate difficulty and decide ACCEPT / REVISE
# ─────────────────────────────────────────────────────────────
def evaluate_difficulty(results: List[StudentResult],
                        paper=None,
                        check_units: bool = True) -> EvaluationResult:   # ← FIX 3: added param
    print("\n[Evaluator Agent] Analyzing student performance...")

    results_map = {r.persona: r for r in results}
    issues      = []

    for persona, (lo, hi) in TARGET_RANGES.items():
        r = results_map.get(persona)
        if not r:
            continue

        score = min(r.percent_score, 100.0)

        if score < lo:
            verdict = "TOO_HARD"
        elif score > hi:
            verdict = "TOO_EASY"
        else:
            verdict = "OK"

        issues.append(DifficultyIssue(
            persona=persona,
            actual_score=score,
            target_min=float(lo),
            target_max=float(hi),
            verdict=verdict
        ))

        ability_summary = {k: v for k, v in PERSONA_K_ABILITY.get(persona, {}).items()}
        status = "✅" if verdict == "OK" else "❌"
        print(f"  {status} {persona}: {score:.1f}% (target {lo}-{hi}%) → {verdict}")
        print(f"     K-ability: {ability_summary}")

    # ← FIX 4: pass check_units down to check_paper_quality
    quality_issues = check_paper_quality(paper, check_units=check_units)
    if quality_issues:
        print(f"  ⚠️  Quality issues detected:")
        for qi in quality_issues:
            print(f"     - {qi}")

    failed = [i for i in issues if i.verdict != "OK"]

    # ── ACCEPT ────────────────────────────────────────────────
    if not failed:
        quality_note = ""
        if quality_issues:
            quality_note = " | WARNINGS: " + " | ".join(quality_issues)
            print(f"  ⚠️  Non-blocking quality warnings present.")
        print("[Evaluator Agent] ✅ Paper ACCEPTED — all personas in target range!")
        return EvaluationResult(
            student_results=results,
            issues=issues,
            decision="ACCEPT",
            revision_instructions="All personas scored within target ranges." + quality_note
        )

    # ── REVISE ────────────────────────────────────────────────
    revision_instructions = build_instructions(failed, results_map)
    if quality_issues:
        revision_instructions += " | QUALITY: " + " | ".join(quality_issues)

    print(f"[Evaluator Agent] ❌ Paper REJECTED — {len(failed)} persona(s) out of range.")
    return EvaluationResult(
        student_results=results,
        issues=issues,
        decision="REVISE",
        revision_instructions=revision_instructions
    )
