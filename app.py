import streamlit as st
import tempfile
import os
from agents.teacher_agent import parse_uploaded_paper
from agents.student_agent import simulate_student
from agents.grader_agent import grade_student
from agents.evaluator_agent import evaluate_difficulty
from graph.pipeline import run_pipeline, compute_balance_score
from core.schemas import K_LEVEL_META, PERSONA_K_ABILITY
from main import extract_text_from_file, parse_units_from_syllabus


# ─────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Exam Paper Generator",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 Autonomous Exam Paper Generator")
st.caption("K-Level Aware | Bloom's Taxonomy | Auto-Balanced")


# ─────────────────────────────────────────────────────────────
# HELPER — Save uploaded file to temp path
# ─────────────────────────────────────────────────────────────
def save_upload(uploaded_file) -> str:
    suffix = "." + uploaded_file.name.split(".")[-1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
        f.write(uploaded_file.read())
        return f.name


# ─────────────────────────────────────────────────────────────
# HELPER — Display paper table
# ─────────────────────────────────────────────────────────────
def show_paper(paper):
    if not paper:
        return

    st.subheader(f"📄 {paper.subject} — {paper.total_marks} Marks")

    part_a = [q for q in paper.questions if q.marks == 2]
    part_b = [q for q in paper.questions if q.marks == 10]

    st.markdown("**PART A — Short Questions (2M)**")
    rows_a = []
    for q in part_a:
        k    = getattr(q, 'k_level', 'K1')
        name = K_LEVEL_META.get(k, {}).get('name', '')
        rows_a.append({
            "Q":          f"Q{q.id}",
            "K Level":    f"{k} ({name})",
            "Difficulty": q.difficulty,
            "Unit":       f"U{q.unit}",
            "Question":   q.text
        })
    st.dataframe(rows_a, width='stretch')

    st.markdown("**PART B — Long Questions (10M)**")
    rows_b = []
    for q in part_b:
        k    = getattr(q, 'k_level', 'K1')
        name = K_LEVEL_META.get(k, {}).get('name', '')
        rows_b.append({
            "Q":          f"Q{q.id}",
            "K Level":    f"{k} ({name})",
            "Difficulty": q.difficulty,
            "Unit":       f"U{q.unit}",
            "Question":   q.text
        })
    st.dataframe(rows_b, width='stretch')


# ─────────────────────────────────────────────────────────────
# HELPER — Display K level bar chart
# ─────────────────────────────────────────────────────────────
def show_k_distribution(paper):
    if not paper:
        return

    st.markdown("**📐 K Level Distribution**")
    cols = st.columns(5)
    for i, k in enumerate(["K1", "K2", "K3", "K4", "K5"]):
        name = K_LEVEL_META[k]["name"]
        q2m  = sum(1 for q in paper.questions
                   if getattr(q, 'k_level', '') == k and q.marks == 2)
        q10m = sum(1 for q in paper.questions
                   if getattr(q, 'k_level', '') == k and q.marks == 10)
        with cols[i]:
            st.metric(label=f"{k} {name}", value=f"{q2m+q10m}",
                      delta=f"2M:{q2m} 10M:{q10m}")


# ─────────────────────────────────────────────────────────────
# HELPER — Display student results
# ─────────────────────────────────────────────────────────────
def show_results(results, paper):
    if not results:
        return

    TARGET   = {"SLOW": (20, 35), "AVERAGE": (50, 65), "TOPPER": (80, 95)}
    possible = sum(q.marks for q in paper.questions)

    st.subheader("📝 Student Performance")

    cols  = st.columns(3)
    icons = {"SLOW": "🔴", "AVERAGE": "🟡", "TOPPER": "🟢"}
    for i, result in enumerate(results):
        lo, hi = TARGET.get(result.persona, (0, 100))
        pct    = min(result.percent_score, 100.0)
        status = "✅ IN RANGE" if lo <= pct <= hi else "❌ OUT OF RANGE"
        with cols[i]:
            st.metric(
                label=f"{icons[result.persona]} {result.persona}",
                value=f"{pct}%",
                delta=f"Target: {lo}-{hi}%"
            )
            st.caption(status)

    for result in results:
        lo, hi = TARGET.get(result.persona, (0, 100))
        pct    = min(result.percent_score, 100.0)

        with st.expander(
            f"{icons[result.persona]} {result.persona} — "
            f"{min(result.total_marks, float(possible))}/{possible} = {pct}%"
        ):
            ability     = PERSONA_K_ABILITY.get(result.persona, {})
            can_full    = [k for k, v in ability.items() if v == "FULL"]
            can_partial = [k for k, v in ability.items() if v == "PARTIAL"]
            st.caption(f"K-ability → FULL: {can_full} | PARTIAL: {can_partial}")

            for ga in result.graded_answers:
                q = next((q for q in paper.questions
                          if q.id == ga.question_id), None)
                if not q:
                    continue

                k        = getattr(q, 'k_level', 'K1')
                max_m    = q.marks
                obtained = min(ga.marks_obtained, float(max_m))

                st.markdown(f"**Q{q.id}** `[{obtained}/{max_m}M]` "
                            f"`{q.difficulty}` `{k}` U{q.unit}")
                st.markdown(f"> {q.text}")
                st.markdown(f"✍️ {ga.answer}")
                st.caption(f"💬 {ga.feedback}")
                st.divider()


# ─────────────────────────────────────────────────────────────
# HELPER — Display evaluator report
# ─────────────────────────────────────────────────────────────
def show_evaluator(evaluation, results):
    if not evaluation:
        return

    st.subheader("📊 Evaluator Report")

    decision = getattr(evaluation, 'decision', 'UNKNOWN')
    if decision == "ACCEPT":
        st.success("✅ Paper ACCEPTED — all personas in target range!")
    else:
        st.error("🔄 Paper REJECTED — revision required")

    if results:
        TARGET = {"SLOW": (20, 35), "AVERAGE": (50, 65), "TOPPER": (80, 95)}
        rows = []
        for r in results:
            lo, hi = TARGET.get(r.persona, (0, 100))
            status = "✅ OK" if lo <= r.percent_score <= hi else "❌ OUT OF RANGE"
            rows.append({
                "Persona": r.persona,
                "Score":   f"{r.percent_score}%",
                "Target":  f"{lo}-{hi}%",
                "Status":  status
            })
        st.dataframe(rows, width='stretch')

    revision = getattr(evaluation, 'revision_instructions', '') or ''
    if "QUALITY:" in revision:
        quality_part = revision.split("QUALITY:")[1].strip()
        with st.expander("⚠️ Quality Warnings"):
            for line in quality_part.split(" | "):
                if line.strip():
                    st.warning(line.strip())

    if revision and decision != "ACCEPT":
        persona_part = revision.split(" | QUALITY:")[0]
        with st.expander("📝 What to fix"):
            for line in persona_part.split(" | "):
                if line.strip():
                    st.info(f"• {line.strip()}")


# ─────────────────────────────────────────────────────────────
# HELPER — Show paper + scores mid-iteration
# ─────────────────────────────────────────────────────────────
def _show_iteration_results(state):
    paper   = state.get("best_paper") or state.get("paper")
    results = state.get("best_results") or state.get("student_results", [])
    if paper:
        show_paper(paper)
        show_k_distribution(paper)
    if results and paper:
        show_results(results, paper)


# ─────────────────────────────────────────────────────────────
# TAB 1 — Upload & Grade
# ─────────────────────────────────────────────────────────────
def tab_upload():
    st.header("🔍 Upload & Grade Existing Paper")

    col1, col2 = st.columns(2)
    with col1:
        qp_file = st.file_uploader(
            "📄 Question Paper",
            type=["txt", "pdf", "docx"],
            key="qp"
        )
    with col2:
        notes_file = st.file_uploader(
            "📝 Notes",
            type=["txt", "pdf", "docx"],
            key="notes1"
        )

    if st.button("▶ Run Analysis", type="primary", key="run1"):
        if not qp_file or not notes_file:
            st.error("Please upload both files first.")
            return

        with st.spinner("Parsing question paper..."):
            qp_path       = save_upload(qp_file)
            notes_path    = save_upload(notes_file)
            qp_content    = extract_text_from_file(qp_path)
            notes_content = extract_text_from_file(notes_path)
            paper         = parse_uploaded_paper(qp_content)

        if not paper or not paper.questions:
            st.error("Could not parse questions from paper.")
            return

        show_paper(paper)
        show_k_distribution(paper)

        with st.spinner("Simulating students..."):
            results  = []
            progress = st.progress(0)
            for i, persona in enumerate(["SLOW", "AVERAGE", "TOPPER"]):
                st.write(f"  → {persona} writing exam...")
                sheet  = simulate_student(persona, paper, notes_content)
                result = grade_student(sheet, paper, notes_content)
                results.append(result)
                progress.progress((i + 1) / 3)

        show_results(results, paper)

        with st.spinner("Evaluating..."):
            evaluation = evaluate_difficulty(
                results=results, paper=paper, check_units=False
            )
        show_evaluator(evaluation, results)

        os.unlink(qp_path)
        os.unlink(notes_path)


# ─────────────────────────────────────────────────────────────
# TAB 2 — Auto Generate
# ─────────────────────────────────────────────────────────────
def tab_generate():
    st.header("⚡ Auto Generate Question Paper")

    # ── Session state init ────────────────────────────────────
    for key, default in {
        "gen_state":     None,
        "gen_inputs":    None,
        "gen_waiting":   False,
        "gen_done":      False,
        "gen_iteration": 0,
        "gen_pdf_bytes": None,
    }.items():
        if key not in st.session_state:
            st.session_state[key] = default

    # ── File uploaders ────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    with col1:
        syllabus_file = st.file_uploader(
            "📚 Syllabus",
            type=["txt", "pdf", "docx", "json"],
            key="syllabus"
        )
    with col2:
        notes_file = st.file_uploader(
            "📝 Notes",
            type=["txt", "pdf", "docx"],
            key="notes2"
        )
    with col3:
        pyq_file = st.file_uploader(
            "📋 Previous Year QP (optional)",
            type=["txt", "pdf", "docx"],
            key="pyq"
        )

    # ── Generate button — loads files and kicks off pipeline ──
    if st.button("🚀 Generate Paper", type="primary", key="run2"):
        if not syllabus_file or not notes_file:
            st.error("Please upload syllabus and notes first.")
            return

        syl_path      = save_upload(syllabus_file)
        notes_path    = save_upload(notes_file)
        syl_content   = extract_text_from_file(syl_path)
        notes_content = extract_text_from_file(notes_path)
        pyq_content   = ""
        if pyq_file:
            pyq_path    = save_upload(pyq_file)
            pyq_content = extract_text_from_file(pyq_path)
            os.unlink(pyq_path)
        os.unlink(syl_path)
        os.unlink(notes_path)

        subject = os.path.splitext(syllabus_file.name)[0]
        units   = parse_units_from_syllabus(syl_content)

        # Save inputs + reset state for fresh run
        st.session_state.gen_inputs    = {
            "subject":  subject,
            "units":    units,
            "notes":    notes_content,
            "syllabus": syl_content,
            "pyq":      pyq_content,
        }
        st.session_state.gen_state     = None
        st.session_state.gen_waiting   = False
        st.session_state.gen_done      = False
        st.session_state.gen_iteration = 0
        st.rerun()

    # ── Run one iteration at a time ───────────────────────────
    if st.session_state.gen_inputs and not st.session_state.gen_done:
        inp = st.session_state.gen_inputs
        st.info(f"📘 Subject: **{inp['subject']}** | "
                f"Units: {inp['units']}")

        if not st.session_state.gen_waiting:
            iteration = st.session_state.gen_iteration
            with st.spinner(f"Running Iteration {iteration + 1} — "
                            "this may take a few minutes..."):
                final_state = run_pipeline(
                    subject      = inp["subject"],
                    units        = inp["units"],
                    total_marks  = 50,
                    notes        = inp["notes"],
                    syllabus     = inp["syllabus"],
                    pyq          = inp["pyq"],
                    resume_state = st.session_state.gen_state,
                )

            st.session_state.gen_state = final_state
            decision = getattr(
                final_state.get("evaluation"), "decision", "REVISE"
            )

            if decision == "ACCEPT":
                st.session_state.gen_done = True
            else:
                st.session_state.gen_waiting = True

            st.rerun()

        # ── Paused — show paper + Continue/Stop buttons ───────
        if st.session_state.gen_waiting:
            state      = st.session_state.gen_state
            best_score = compute_balance_score(
                state.get("best_results") or []
            )
            iteration = st.session_state.gen_iteration + 1

            _show_iteration_results(state)

            st.warning(
                f"⚠️ Paper not fully balanced. "
                f"Best score: **{best_score:.1f}/1000** | "
                f"Iteration: **{iteration}/5**"
            )

            col1, col2 = st.columns(2)
            with col1:
                if st.button("▶️ Continue to Next Iteration",
                             type="primary", key="btn_continue"):
                    st.session_state.gen_waiting    = False
                    st.session_state.gen_iteration += 1
                    st.rerun()
            with col2:
                if st.button("🛑 Stop & Use Best Paper",
                             key="btn_stop"):
                    if state.get("best_paper"):
                        state["paper"]           = state["best_paper"]
                        state["student_results"] = state["best_results"]
                        st.session_state.gen_state = state
                    st.session_state.gen_done    = True
                    st.session_state.gen_waiting = False
                    st.rerun()

    # ── Done — show final paper ───────────────────────────────
    if st.session_state.gen_done and st.session_state.gen_state:
        state         = st.session_state.gen_state
        final_paper   = state.get("paper")
        final_results = (state.get("student_results") or
                         state.get("best_results", []))
        k_history     = state.get("k_history", [])

        if not final_paper:
            st.error("Paper generation failed.")
            return

        st.success("✅ Paper ready!")
        show_paper(final_paper)
        show_k_distribution(final_paper)

        if final_results:
            show_results(final_results, final_paper)

        show_evaluator(state.get("evaluation"), final_results)

        if k_history:
            with st.expander("📐 K Level Evolution across iterations"):
                for entry in k_history:
                    st.write(
                        f"Iteration {entry['iteration']+1}: "
                        f"2M → {entry['audit'].get('2M', {})} | "
                        f"10M → {entry['audit'].get('10M', {})}"
                    )

        from main import export_pdf
        pdf_bytes = export_pdf(state)

        if pdf_bytes:
            st.download_button(
                label="📥 Download PDF",
                data=pdf_bytes,
                file_name=f"{state['subject']}_question_paper.pdf",
                mime="application/pdf",
                key="btn_download_pdf"
            )
        else:
            st.error("PDF generation failed.")

        # Reset for a new paper
        if st.button("🔄 Generate New Paper", key="btn_reset"):
            st.session_state.gen_state     = None
            st.session_state.gen_inputs    = None
            st.session_state.gen_waiting   = False
            st.session_state.gen_done      = False
            st.session_state.gen_iteration = 0
            st.rerun()


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["🔍 Upload & Grade", "⚡ Auto Generate"])

with tab1:
    tab_upload()

with tab2:
    tab_generate()
