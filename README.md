🎓 Intelligent Question Paper Generation System

> Automated, Bloom's Taxonomy-aligned exam paper creation using a 
> Multi-Agent LLM Pipeline — built in 48 hours for a Hackathon.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-red)
![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM-green)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-purple)

---

## 🚀 What it does

Automatically generates a **balanced 50-mark question paper** from just:
- 📚 A syllabus file
- 📝 Course notes
- 📋 Previous year question paper (optional)

The system simulates 3 student personas writing the exam, grades them,
and iteratively revises the paper until difficulty targets are met.

---

## 🎯 Difficulty Targets

| Persona  | Target Score | K-Level Ability         |
|----------|-------------|--------------------------|
| 🔴 SLOW    | 20–35%      | K1 only                  |
| 🟡 AVERAGE | 50–65%      | K1–K3 (partial K4)       |
| 🟢 TOPPER  | 80–95%      | K1–K5 (partial K5)       |

---

## 🧠 Bloom's Taxonomy K-Levels

| Level | Name       | Verb Examples              |
|-------|------------|----------------------------|
| K1    | Remember   | Define, List, State, Name  |
| K2    | Understand | Explain, Describe, Summarize|
| K3    | Apply      | Write, Solve, Implement    |
| K4    | Analyze    | Analyze, Compare, Discuss  |
| K5    | Evaluate   | Evaluate, Justify, Assess  |

---

## 🏗️ System Architecture

Syllabus + Notes + PYQ
↓
🧑‍🏫 Teacher Agent — Generates 13 questions (10×2M + 3×10M)
↓
✅ Validator Agent — Checks questions against course notes
↓
🔄 Refill Agent — Fills rejected question slots
↓
👥 Student Agents (3×) — SLOW / AVERAGE / TOPPER write the exam
↓
📊 Grader Agent — Scores each answer with K-level rubrics
↓
🎯 Evaluator Agent — Checks balance, decides ACCEPT or REVISE
↓
📄 OUTPUT: Balanced Question Paper (PDF export)

text

---

## 📦 Tech Stack

| Layer         | Technology                  |
|---------------|-----------------------------|
| LLM Inference | Ollama (Mistral 7B, local)  |
| Orchestration | LangGraph                   |
| Backend       | Python 3.10+                |
| Frontend      | Streamlit                   |
| PDF Export    | FPDF                        |

---

## ⚙️ Setup & Installation

### 1. Clone the repo
```bash
git clone https://github.com/yuvaraj-naicker/exam-agent.git
cd exam-agent
2. Create virtual environment
bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux/Mac
3. Install dependencies
bash
pip install -r requirements.txt
4. Install and run Ollama
bash
# Download from https://ollama.ai
ollama pull mistral
ollama serve
5. Run the app
bash
# Streamlit UI
streamlit run app.py

# OR Command Line
python main.py
🖥️ Usage
Option 1 — Auto Generate
Upload Syllabus (.txt, .pdf, .docx)

Upload Notes (.txt, .pdf, .docx)

Upload Previous Year QP (optional)

Click 🚀 Generate Paper

After each iteration, choose to Continue or Stop & Use Best Paper

Export as PDF

Option 2 — Upload & Grade
Upload an existing Question Paper

Upload Notes

Click ▶ Run Analysis

View per-persona scores and evaluator report

📁 Project Structure
text
exam_agent/
├── agents/
│   ├── teacher_agent.py      # Question generation & revision
│   ├── student_agent.py      # Persona-based answer simulation
│   ├── grader_agent.py       # K-level rubric grading
│   ├── evaluator_agent.py    # Balance analysis & decision
│   ├── validator_agent.py    # Content validation against notes
│   └── pyq_agent.py          # Previous year Q extraction
├── core/
│   ├── schemas.py            # Question, Paper, Result dataclasses
│   ├── config.py             # Model names, constants
│   ├── state.py              # Pipeline state definition
│   └── prompts.py            # Persona prompt templates
├── graph/
│   └── pipeline.py           # LangGraph orchestration loop
├── app.py                    # Streamlit UI
├── main.py                   # CLI entry point
└── requirements.txt
📊 Performance
Metric	Value
Questions per paper	13 (10×2M + 3×10M)
Total marks	50
Max iterations	5
Avg time per iteration	~2–3 min (optimized)
Acceptance rate (iter 1)	~40–50%
Acceptance rate (iter 2–3)	~80–90%
🔮 Future Work
 MCQ / True-False question format support

 LMS integration (Moodle, Canvas)

 Embedding-based semantic validation

 Fine-tuned models per domain (CSE, ECE, Mechanical)

 Adaptive difficulty from historical cohort data

 Question bank management & reusability

## 👤 Author

**Yuvaraj Naicker**  
ECE 3rd Year | Manakula Vinayagar Institute of Technology, Pondicherry  
[GitHub](https://github.com/yuvaraj-naicker) · [LinkedIn](https://linkedin.com/in/yuvaraj-naicker)

🏆 Built At
48-Hour Hackathon — March 2026
