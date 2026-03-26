import json
import os
import re
import tkinter as tk
from tkinter import filedialog

import PyPDF2
from docx import Document

from graph.pipeline import run_pipeline, display_paper_preview
from agents.student_agent import simulate_student
from agents.grader_agent import grade_student
from agents.evaluator_agent import evaluate_difficulty
from core.schemas import PERSONA_K_ABILITY, K_LEVEL_META


# ─────────────────────────────────────────────────────────────
# FILE UTILITIES
# ─────────────────────────────────────────────────────────────
def pick_file(title: str, filetypes: list) -> str:
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    path = filedialog.askopenfilename(title=title, filetypes=filetypes)
    root.destroy()
    return path


def extract_text_from_file(file_path: str) -> str:
    ext = file_path.split(".")[-1].lower()

    if ext == "txt":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    elif ext == "pdf":
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                return "\n".join(
                    p.extract_text() for p in pdf.pages if p.extract_text()
                )
        except Exception:
            try:
                text = ""
                with open(file_path, "rb") as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        text += page.extract_text() or ""
                return text
            except Exception as e:
                print(f"❌ PDF read error: {e}")
                return ""

    elif ext == "docx":
        try:
            doc = Document(file_path)
            return "\n".join([p.text for p in doc.paragraphs])
        except Exception as e:
            print(f"❌ DOCX read error: {e}")
            return ""

    else:
        print(f"❌ Unsupported format: .{ext}")
        return ""


def parse_units_from_syllabus(content: str) -> list:
    lines = content.split("\n")
    units = []
    for line in lines:
        m = re.search(r'(unit|module)\s*(\d+)[:\s-]+(.+)', line, re.IGNORECASE)
        if m:
            units.append({"id": int(m.group(2)), "name": m.group(3).strip()[:60]})
    if not units:
        units = [{"id": i, "name": f"Unit {i}"} for i in range(1, 5)]
    return units


# ─────────────────────────────────────────────────────────────
# DISPLAY — Question Paper
# ─────────────────────────────────────────────────────────────
def display_paper(paper):
    if not paper:
        return

    part_a = [q for q in paper.questions if q.marks <= 2]
    part_b = [q for q in paper.questions if q.marks > 2]

    print("\n" + "=" * 65)
    print("📄  QUESTION PAPER")
    print("=" * 65)
    print(f"  Subject : {paper.subject}")
    print(f"  Total   : {sum(q.marks for q in paper.questions)} Marks")
    print("-" * 65)

    print(f"\n  PART A — Short Questions  ({len(part_a)} × 2 = {sum(q.marks for q in part_a)} Marks)")
    print(f"  {'No':<4} {'K':<4} {'Diff':<8} {'Unit':<6} Question")
    print(f"  {'-' * 58}")
    for q in part_a:
        k    = getattr(q, 'k_level', 'K1')
        meta = K_LEVEL_META.get(k, {})
        text = q.text[:55] + "..." if len(q.text) > 55 else q.text
        print(f"  Q{q.id:<3} {k:<4} {q.difficulty:<8} U{q.unit:<5} {text}")
        print(f"       └─ {meta.get('name','')}")

    print(f"\n  PART B — Long Questions   ({len(part_b)} × 10 = {sum(q.marks for q in part_b)} Marks)")
    print(f"  {'No':<4} {'K':<4} {'Diff':<8} {'Unit':<6} Question")
    print(f"  {'-' * 58}")
    for q in part_b:
        k    = getattr(q, 'k_level', 'K1')
        meta = K_LEVEL_META.get(k, {})
        text = q.text[:55] + "..." if len(q.text) > 55 else q.text
        print(f"  Q{q.id:<3} {k:<4} {q.difficulty:<8} U{q.unit:<5} {text}")
        print(f"       └─ {meta.get('name','')} | Verbs: {', '.join(meta.get('verbs', [])[:3])}")

    print("=" * 65)


# ─────────────────────────────────────────────────────────────
# DISPLAY — Student answers + scores
# ─────────────────────────────────────────────────────────────
def display_student_answers_result(results: list, paper):
    if not results or not paper:
        return

    TARGET = {"SLOW": (20, 35), "AVERAGE": (50, 65), "TOPPER": (80, 95)}
    possible = sum(q.marks for q in paper.questions)

    print("\n" + "=" * 65)
    print("📝  STUDENT ANSWERS & SCORES")
    print("=" * 65)

    for result in results:
        lo, hi = TARGET.get(result.persona, (0, 100))
        pct    = min(result.percent_score, 100.0)
        total  = min(result.total_marks, float(possible))
        status = "✅ IN RANGE" if lo <= pct <= hi else "❌ OUT OF RANGE"
        icon   = "🟢" if pct >= 80 else "🟡" if pct >= 50 else "🔴"

        # K ability summary for this persona
        ability     = PERSONA_K_ABILITY.get(result.persona, {})
        can_full    = [k for k, v in ability.items() if v == "FULL"]
        can_partial = [k for k, v in ability.items() if v == "PARTIAL"]

        print(f"\n  {'─' * 62}")
        print(f"  {icon} {result.persona:<10} {total}/{possible} = {pct}%  {status}")
        print(f"     Target: {lo}-{hi}%  |  K-ability: FULL={can_full}  PARTIAL={can_partial}")
        print(f"  {'─' * 62}")

        for ga in result.graded_answers:
            q = next((q for q in paper.questions if q.id == ga.question_id), None)
            if not q:
                continue

            k        = getattr(q, 'k_level', 'K1')
            max_m    = q.marks
            obtained = min(ga.marks_obtained, float(max_m))
            exp_abil = ability.get(k, "NONE")
            k_label  = f"K{k[-1]} ({K_LEVEL_META.get(k, {}).get('name', '')})"

            print(f"\n  Q{q.id:<3} [{obtained}/{max_m}M] {q.difficulty:<7} {k_label:<22} (expected: {exp_abil})")
            print(f"  📋 {q.text}...")
            print(f"  ✍️  {ga.answer[:110]}...")
            print(f"  💬 {ga.feedback}")


# ─────────────────────────────────────────────────────────────
# DISPLAY — Evaluator report with K audit
# ─────────────────────────────────────────────────────────────
def display_evaluator_report(evaluation, results: list = None, k_history: list = None):
    if not evaluation:
        return

    print("\n" + "=" * 65)
    print("📊  EVALUATOR REPORT")
    print("=" * 65)

    decision = getattr(evaluation, 'decision', 'UNKNOWN')
    if decision == "ACCEPT":
        print(f"\n  ✅ Paper ACCEPTED — all personas in target range!")
    else:
        print(f"\n  🔄 Paper REJECTED — revision required")

    # ── Per-persona score table ───────────────────────────────
    if results:
        TARGETS = {"SLOW": (20, 35), "AVERAGE": (50, 65), "TOPPER": (80, 95)}
        print(f"\n  {'PERSONA':<12} {'SCORE':<10} {'TARGET':<12} {'STATUS'}")
        print(f"  {'─' * 50}")
        for r in results:
            lo, hi = TARGETS.get(r.persona, (0, 100))
            status = "✅ OK" if lo <= r.percent_score <= hi else "❌ OUT OF RANGE"
            print(f"  {r.persona:<12} {r.percent_score:<10} {lo}-{hi}%{'':<6} {status}")

    # ── K level distribution history ──────────────────────────
    if k_history:
        print(f"\n  📐 K Level Distribution History:")
        for entry in k_history:
            it    = entry.get("iteration", "?")
            audit = entry.get("audit", {})
            print(f"    Iteration {it + 1}:")
            print(f"      2M  → {audit.get('2M', {})}")
            print(f"      10M → {audit.get('10M', {})}")

    # ── Persona issues (verdict only) ─────────────────────────
    issues = getattr(evaluation, 'issues', []) or []
    non_ok = [i for i in issues if i.verdict != "OK"]
    if non_ok:
        print(f"\n  ❌ Out-of-range Personas:")
        for issue in non_ok:
            print(f"    ❌ {issue.persona}: {issue.actual_score}% "
                  f"(target {issue.target_min}-{issue.target_max}%) → {issue.verdict}")

    # ── Quality warnings parsed from revision_instructions ────  ← ADD HERE
    revision = getattr(evaluation, 'revision_instructions', '') or ''
    if "QUALITY:" in revision:
        quality_part = revision.split("QUALITY:")[1].strip()
        print(f"\n  ⚠️  Quality Warnings:")
        for line in quality_part.split(" | "):
            if line.strip():
                print(f"    - {line.strip()}")

    # ── Revision instructions (persona part only) ─────────────
    if revision and decision != "ACCEPT":
        persona_part = revision.split(" | QUALITY:")[0]   # strip quality part
        print(f"\n  📝 What to fix:")
        for line in persona_part.split(" | "):
            if line.strip():
                print(f"     • {line.strip()}")

    print("=" * 65)


# ─────────────────────────────────────────────────────────────
# DISPLAY — K level summary (standalone)
# ─────────────────────────────────────────────────────────────
def display_k_summary(paper):
    """Show K level breakdown of final accepted paper."""
    if not paper:
        return

    print("\n  📐 Final K Level Distribution:")
    print(f"  {'K':<5} {'Name':<16} {'2M':<6} {'10M':<6} Total")
    print(f"  {'─' * 40}")

    for k in ["K1", "K2", "K3", "K4", "K5"]:
        name  = K_LEVEL_META[k]["name"]
        q2m   = sum(1 for q in paper.questions if getattr(q, 'k_level', '') == k and q.marks == 2)
        q10m  = sum(1 for q in paper.questions if getattr(q, 'k_level', '') == k and q.marks == 10)
        total = q2m + q10m
        bar   = "█" * total
        if total > 0:
            print(f"  {k:<5} {name:<16} {q2m:<6} {q10m:<6} {bar}")

    print()


# ─────────────────────────────────────────────────────────────
# EXPORT — PDF with K level
# ─────────────────────────────────────────────────────────────
def export_pdf(final_state) -> bytes | None:
    from fpdf import FPDF

    paper     = final_state.get("paper")
    if not paper:
        return None
    results   = final_state.get("student_results", [])
    k_history = final_state.get("k_history", [])
    max_marks = sum(q.marks for q in paper.questions)

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)

    # ── Page 1: Question Paper ────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, f"QUESTION PAPER - {paper.subject}",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, f"Total Marks: {max_marks}    Time: 3 Hours",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    # Part A
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "PART A - Answer ALL Questions (10 x 2 = 20 Marks)",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 10)
    for q in [x for x in paper.questions if x.marks == 2]:
        k    = getattr(q, 'k_level', 'K1')
        text = f"Q{q.id}. [{k}] {q.text} ({q.marks}M)"
        text = text.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 7, text)
        pdf.ln(1)

    pdf.ln(4)

    # Part B
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "PART B - Answer ALL Questions (3 x 10 = 30 Marks)",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 10)
    for q in [x for x in paper.questions if x.marks == 10]:
        k    = getattr(q, 'k_level', 'K1')
        name = K_LEVEL_META.get(k, {}).get("name", "")
        text = f"Q{q.id}. [{k} - {name}] {q.text} ({q.marks}M)"
        text = text.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 7, text)
        pdf.ln(1)

    # ── Page 2: K Level Report ────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, "BLOOM'S TAXONOMY (K LEVEL) REPORT",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(20, 7, "K")
    pdf.cell(40, 7, "Level")
    pdf.cell(20, 7, "2M Qs")
    pdf.cell(20, 7, "10M Qs")
    pdf.ln()
    pdf.set_font("Helvetica", "", 10)
    for k in ["K1", "K2", "K3", "K4", "K5"]:
        name = K_LEVEL_META[k]["name"]
        q2m  = sum(1 for q in paper.questions
                   if getattr(q, 'k_level', '') == k and q.marks == 2)
        q10m = sum(1 for q in paper.questions
                   if getattr(q, 'k_level', '') == k and q.marks == 10)
        pdf.cell(20, 6, k)
        pdf.cell(40, 6, name)
        pdf.cell(20, 6, str(q2m))
        pdf.cell(20, 6, str(q10m))
        pdf.ln()

    # ── Page 3: Student Performance ──────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, "STUDENT PERFORMANCE REPORT",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    for r in results:
        capped_total   = min(r.total_marks, float(max_marks))
        capped_percent = min(r.percent_score, 100.0)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8,
                 f"{r.persona}: {capped_percent}%  ({capped_total}/{max_marks})",
                 new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        for g in r.graded_answers:
            q        = next((q for q in paper.questions if q.id == g.question_id), None)
            max_m    = q.marks if q else 0
            k        = getattr(q, 'k_level', 'K1') if q else 'K1'
            obtained = min(g.marks_obtained, float(max_m))
            text     = f"  Q{g.question_id} [{k}]: {obtained}/{max_m} — {g.feedback}"
            text     = text.encode("latin-1", "replace").decode("latin-1")
            pdf.cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    pdf_bytes = pdf.output(dest="S")
    if isinstance(pdf_bytes, str):
        pdf_bytes = pdf_bytes.encode("latin-1")

    os.makedirs("output", exist_ok=True)
    path = "output/question_paper.pdf"
    with open(path, "wb") as f:
        f.write(pdf_bytes)
    print(f"\n  ✅ PDF saved → {path}")

    return bytes(pdf_bytes)


# ─────────────────────────────────────────────────────────────
# OPTION 1 — Upload & Grade an existing paper
# ─────────────────────────────────────────────────────────────
def option1_manual_upload():
    print("\n🤖  OPTION 1: UPLOAD & GRADE EXISTING PAPER")
    print("=" * 65)

    # Step 1: Question paper
    print("\n📄 Step 1: Select QUESTION PAPER file...")
    qp_file = pick_file("Select Question Paper",
                        [("Supported", "*.txt *.pdf *.docx"), ("All", "*.*")])
    if not qp_file:
        print("❌ No file selected.")
        return

    qp_content = extract_text_from_file(qp_file)
    if not qp_content:
        print("❌ Could not read file.")
        return
    print(f"  ✅ Loaded: {os.path.basename(qp_file)} ({len(qp_content)} chars)")

    # Step 2: Parse paper
    from agents.teacher_agent import parse_uploaded_paper
    paper = parse_uploaded_paper(qp_content)
    if not paper or not paper.questions:
        print("❌ Could not parse questions.")
        return

    display_paper(paper)
    display_k_summary(paper)   # ← NEW: show K distribution of uploaded paper

    # Step 3: Notes
    print("\n📝 Step 2: Select NOTES file...")
    notes_file = pick_file("Select Notes File",
                           [("Supported", "*.txt *.pdf *.docx"), ("All", "*.*")])
    if not notes_file:
        print("❌ No file selected.")
        return

    notes_content = extract_text_from_file(notes_file)
    if not notes_content:
        print("❌ Could not read notes.")
        return
    print(f"  ✅ Loaded: {os.path.basename(notes_file)} ({len(notes_content)} chars)")

    # Step 4: Simulate + grade
    print(f"\n--- Students Writing Exam ---")
    results = []
    for persona in ["SLOW", "AVERAGE", "TOPPER"]:
        sheet  = simulate_student(persona, paper, notes_content)
        result = grade_student(sheet, paper, notes_content)
        results.append(result)

    # Step 5: Display
    display_student_answers_result(results, paper)
# option1_manual_upload()
    evaluation = evaluate_difficulty(results=results, paper=paper, check_units=False)
    display_evaluator_report(evaluation, results=results)

    # Step 6: Export
    save = input("\n💾 Export PDF? (y/n): ").strip().lower()
    if save == "y":
        export_pdf({"paper": paper, "student_results": results, "k_history": []})


# ─────────────────────────────────────────────────────────────
# OPTION 2 — Auto Generate Paper
# ─────────────────────────────────────────────────────────────
def option2_auto_generate():
    print("\n🤖  OPTION 2: AUTO GENERATE QUESTION PAPER")
    print("=" * 65)

    # Step 1: Syllabus
    print("\n📂 Step 1: Select SYLLABUS file...")
    syllabus_file = pick_file("Select Syllabus",
                              [("Supported", "*.txt *.pdf *.docx *.json"), ("All", "*.*")])
    if not syllabus_file:
        print("❌ No file selected.")
        return
    syllabus_content = extract_text_from_file(syllabus_file)
    if not syllabus_content:
        print("❌ Could not read syllabus.")
        return
    print(f"  ✅ Loaded: {os.path.basename(syllabus_file)}")

    # Step 2: Notes
    print("\n📂 Step 2: Select NOTES file...")
    notes_file = pick_file("Select Notes",
                           [("Supported", "*.txt *.pdf *.docx"), ("All", "*.*")])
    if not notes_file:
        print("❌ No file selected.")
        return
    notes_content = extract_text_from_file(notes_file)
    if not notes_content:
        print("❌ Could not read notes.")
        return
    print(f"  ✅ Loaded ({len(notes_content)} chars)")

    # Step 3: PYQ (optional)
    print("\n📂 Step 3: Select PREVIOUS YEAR QP (close dialog to skip)...")
    pyq_file    = pick_file("Select PYQ (close to skip)",
                            [("Supported", "*.txt *.pdf *.docx"), ("All", "*.*")])
    pyq_content = ""
    if pyq_file:
        pyq_content = extract_text_from_file(pyq_file)
        print(f"  ✅ PYQ loaded ({len(pyq_content)} chars)")
    else:
        print("  ⏭️  PYQ skipped")

    # Step 4: Parse subject & units
    subject = os.path.splitext(os.path.basename(syllabus_file))[0]
    units   = parse_units_from_syllabus(syllabus_content)
    print(f"\n  📘 Subject : {subject}")
    print(f"  📚 Units   : {[u['name'] for u in units]}")

    # Step 5: Run pipeline
    print("\n🚀 Starting pipeline...\n")
    final_state = run_pipeline(
        subject=subject,
        units=units,
        total_marks=50,
        notes=notes_content,
        syllabus=syllabus_content,
        pyq=pyq_content
    )

    # Step 6: Display results
    final_paper   = final_state.get("paper")
    final_results = (final_state.get("student_results") or
                     final_state.get("best_results", []))
    k_history     = final_state.get("k_history", [])

    if not final_paper:
        print("❌ No paper generated.")
        return

    display_paper(final_paper)
    display_k_summary(final_paper)     # ← NEW: final K level breakdown

    if final_results:
        display_student_answers_result(final_results, final_paper)

    display_evaluator_report(
        final_state.get("evaluation"),
        results=final_results,
        k_history=k_history            # ← NEW: show K evolution across iterations
    )

    # Step 7: Export
    save = input("\n💾 Export PDF? (y/n): ").strip().lower()
    if save == "y":
        export_pdf(final_state)


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
def main():
    print("\n" + "🎓 " * 15)
    print("   AUTONOMOUS EXAM PAPER GENERATOR  (K-Level Aware)")
    print("🎓 " * 15)
    print("""
    ┌─────────────────────────────────────────────────────┐
    │                                                     │
    │  1. Check Your Question Paper                       │
    │     Upload paper → 3 student personas solve it      │
    │     → K level analysis + improvement suggestions    │
    │                                                     │
    │  2. Auto Generate Question Paper                    │
    │     AI generates with K1-K5 Bloom's slots           │
    │     → Self-corrects until balanced → Export PDF     │
    │                                                     │
    └─────────────────────────────────────────────────────┘
    """)

    choice = input("  Enter your choice (1 or 2): ").strip()

    if choice == "1":
        option1_manual_upload()
    elif choice == "2":
        option2_auto_generate()
    else:
        print("❌ Invalid choice. Enter 1 or 2.")


if __name__ == "__main__":
    main()
