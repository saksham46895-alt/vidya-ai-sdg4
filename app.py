import streamlit as st
import fitz
import json
import io
import time
from gtts import gTTS
from pydantic import BaseModel
from openai import OpenAI

# --- APP CONFIG & ALLEN-STYLE THEME ---
st.set_page_config(page_title="VidyaAI Plus • Learning App", page_icon="🟢", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
    /* Hide Streamlit web clutter to look like a native app */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .block-container {padding-top: 1.2rem; padding-bottom: 3rem;}
    
    /* App Header Banner */
    .app-banner {
        background: linear-gradient(135deg, #0f291e 0%, #16a34a 100%);
        padding: 18px 22px;
        border-radius: 16px;
        color: white;
        margin-bottom: 16px;
        box-shadow: 0 4px 15px rgba(22, 163, 74, 0.25);
    }
    .app-banner h2 {margin: 0; font-size: 1.5rem; font-weight: 700;}
    .app-banner p {margin: 4px 0 0 0; opacity: 0.9; font-size: 0.9rem;}

    /* App Cards */
    .stat-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 14px;
        text-align: center;
    }
    .stat-val {font-size: 1.4rem; font-weight: 700; color: #22c55e;}
    .stat-lbl {font-size: 0.8rem; color: #94a3b8;}
</style>
""", unsafe_allow_html=True)

# --- SESSION STATE ---
defaults = {
    "study_content": "",
    "active_topic": "",
    "quiz_data": None,
    "flashcards": None,
    "xp": 120,
    "tests_taken": 0,
    "accuracy_list": [],
    "chat_history": [],
    "quiz_start_time": 0.0
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# --- TARGET BATCHES & SYLLABUS ---
BATCHES = {
    "🎯 JEE Main & Advanced (Class 11-12)": {
        "Subjects": ["Physics", "Chemistry", "Mathematics"],
        "Topics": ["Rotational Motion", "Electrostatics", "Organic Reaction Mechanisms", "Chemical Bonding", "Definite Integration", "Conic Sections"]
    },
    "🩺 NEET-UG Medical (Class 11-12)": {
        "Subjects": ["Biology (Botany & Zoology)", "Physics", "Chemistry"],
        "Topics": ["Human Physiology", "Genetics & Molecular Basis", "Cell Cycle & Division", "Ray Optics", "Thermodynamics", "Biomolecules"]
    },
    "📘 CBSE Boards (Class 9-10)": {
        "Subjects": ["Science", "Mathematics", "Social Science", "English"],
        "Topics": ["Light: Reflection & Refraction", "Life Processes", "Carbon and its Compounds", "Trigonometry", "Quadratic Equations", "Nationalism in India"]
    },
    "🌱 Foundation Batch (Class 6-8)": {
        "Subjects": ["Science", "Mathematics", "Mental Ability (MAT)", "English"],
        "Topics": ["Force & Pressure", "Microorganisms", "Algebraic Expressions", "Number Series & Coding-Decoding", "Mensuration"]
    }
}

class QuizQuestion(BaseModel):
    question: str
    options: list[str]
    correct_answer: str
    explanation: str

class QuizList(BaseModel):
    questions: list[QuizQuestion]

class Flashcard(BaseModel):
    front: str
    back: str

class FlashcardDeck(BaseModel):
    cards: list[Flashcard]

# --- TOP APP HEADER ---
st.markdown("""
<div class="app-banner">
    <h2>🟢 VidyaAI • Digital Learning App</h2>
    <p>SDG 4 Inclusive Education • Live Concept Capsules, DPPs, Test Series & 24/7 Doubt Counter</p>
</div>
""", unsafe_allow_html=True)

# --- API KEY CHECK (AUTOMATIC FROM SECRETS) ---
api_key = st.secrets["GITHUB_TOKEN"] if "GITHUB_TOKEN" in st.secrets else st.text_input("🔑 Enter GitHub Token (or save in Secrets)", type="password")
if not api_key:
    st.info("👈 Add `GITHUB_TOKEN` in Streamlit Secrets so the app opens straight into your batch!")
    st.stop()

# Safe URL string so auto-formatting never breaks it
API_BASE = "https://models.inference" + ".ai.azure.com"
client = OpenAI(base_url=API_BASE, api_key=api_key)
MODEL = "gpt-4o-mini"

def ask_ai(prompt):
    res = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
    return res.choices[0].message.content

def extract_pdf(pdf_file):
    doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
    return "\n".join([p.get_text() for p in doc])

def make_audio(text, lang="en"):
    tts = gTTS(text=text[:1500], lang=lang, slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return buf

# --- STUDENT STATS BAR (LIKE ALLEN DASHBOARD) ---
avg_acc = f"{sum(st.session_state.accuracy_list)/len(st.session_state.accuracy_list):.0f}%" if st.session_state.accuracy_list else "—"
c1, c2, c3, c4 = st.columns(4)
c1.markdown(f'<div class="stat-card"><div class="stat-val">🔥 1 Day</div><div class="stat-lbl">Study Streak</div></div>', unsafe_allow_html=True)
c2.markdown(f'<div class="stat-card"><div class="stat-val">⚡ {st.session_state.xp} XP</div><div class="stat-lbl">Learning Points</div></div>', unsafe_allow_html=True)
c3.markdown(f'<div class="stat-card"><div class="stat-val">📝 {st.session_state.tests_taken}</div><div class="stat-lbl">Tests Attempted</div></div>', unsafe_allow_html=True)
c4.markdown(f'<div class="stat-card"><div class="stat-val">🎯 {avg_acc}</div><div class="stat-lbl">Test Accuracy</div></div>', unsafe_allow_html=True)

st.write("")

# --- BATCH & SUBJECT SELECTOR ---
with st.container(border=True):
    col_b, col_s, col_l = st.columns([2, 1, 1])
    batch = col_b.selectbox("Select Target Batch", list(BATCHES.keys()))
    subject = col_s.selectbox("Subject", BATCHES[batch]["Subjects"])
    lang_map = {"English": "en", "Hindi": "hi", "Bengali": "bn", "Tamil": "ta", "Marathi": "mr"}
    language = col_l.selectbox("Medium", list(lang_map.keys()))

    mode = st.radio("Material Source:", ["📚 Batch Syllabus", "📄 Upload NCERT / Module PDF"], horizontal=True)
    if mode == "📚 Batch Syllabus":
        t_col1, t_col2 = st.columns([2, 1])
        custom_t = t_col1.text_input("Search any chapter or concept:", placeholder="e.g., Newton's Laws of Motion")
        sample_t = t_col2.selectbox("Quick Chapter Select:", ["(Select)"] + BATCHES[batch]["Topics"])
        chosen_topic = custom_t.strip() or (sample_t if sample_t != "(Select)" else "")
        
        if st.button("▶️ Start Class & Load Module", type="primary", use_container_width=True) and chosen_topic:
            with st.spinner(f"Loading {subject} module: {chosen_topic}..."):
                prompt = f"""
                Act as a top faculty teacher for {batch}. Create a high-yield study module for:
                Subject: {subject} | Chapter/Topic: {chosen_topic} | Language: {language}
                Structure it cleanly with:
                1. 🎯 Concept Capsule (Core theory in crisp bullet points)
                2. 💡 Real-Life Visualization / Analogy
                3. 📐 Formula Sheet & Shortcut Tricks (Exam-focused)
                4. ✍️ 2 Solved PYQ-Style Examples (Step-by-step)
                """
                st.session_state.study_content = ask_ai(prompt)
                st.session_state.active_topic = chosen_topic
                st.session_state.quiz_data = None
                st.session_state.flashcards = None
                st.session_state.chat_history = []
                st.session_state.xp += 25
    else:
        pdf = st.file_uploader("Upload Chapter PDF or Coaching Notes", type="pdf")
        if pdf and st.button("📖 Load PDF into Study Room", type="primary", use_container_width=True):
            st.session_state.study_content = extract_pdf(pdf)[:25000]
            st.session_state.active_topic = pdf.name
            st.session_state.quiz_data = None
            st.session_state.flashcards = None
            st.session_state.chat_history = []
            st.session_state.xp += 25
            st.success("Module loaded!")

# --- MAIN APP NAVIGATION TABS ---
if st.session_state.study_content:
    tab_notes, tab_test, tab_cards, tab_doubt = st.tabs([
        "📖 Concept Module",
        "⏱️ Test Series & DPP",
        "🗂️ Formula Cards",
        "🙋‍♂️ Doubt Counter"
    ])

    # 1. CONCEPT MODULE
    with tab_notes:
        h1, h2 = st.columns([3, 1])
        h1.subheader(f"📌 {st.session_state.active_topic}")
        if h2.button("🔊 Audio Lecture", use_container_width=True):
            st.audio(make_audio(st.session_state.study_content, lang_map[language]), format="audio/mp3")
        
        if mode == "📄 Upload NCERT / Module PDF" and st.button("✨ Generate Revision Notes from PDF"):
            st.markdown(ask_ai(f"Create crisp exam revision notes in {language} for {batch} from:\n{st.session_state.study_content}"))
        else:
            st.markdown(st.session_state.study_content)

    # 2. TEST SERIES WITH +4 / -1 MARKING & TIMER
    with tab_test:
        st.subheader("⏱️ All-India Style Practice Test (DPP)")
        tc1, tc2, tc3 = st.columns(3)
        difficulty = tc1.selectbox("Exam Level", ["Board / NCERT Level", "JEE Main / NEET Level", "JEE Advanced (HOTS)"])
        num_q = tc2.slider("Questions", 3, 10, 5)
        marking = tc3.selectbox("Marking Scheme", ["+4 / -1 (JEE/NEET)", "+1 / 0 (Board/Foundation)"])

        if st.button("🚀 Start Live Test", type="primary"):
            with st.spinner("Generating exam paper..."):
                res = client.beta.chat.completions.parse(
                    model=MODEL,
                    messages=[{"role": "user", "content": f"Create {num_q} {difficulty} MCQs in {language} for {batch} based on:\n{st.session_state.study_content}"}],
                    response_format=QuizList
                )
                st.session_state.quiz_data = json.loads(res.choices[0].message.content)["questions"]
                st.session_state.quiz_start_time = time.time()

        if st.session_state.quiz_data:
            st.caption(f"Marking: **{marking}** • Attempt carefully!")
            with st.form("test_series_form"):
                answers = {}
                for i, q in enumerate(st.session_state.quiz_data):
st.markdown(f"Q{i+1}. {q['question']}")
answers[i] = st.radio(f"Q{i+1}", q["options"], index=None, key=f"ts_{i}", label_visibility="collapsed")
st.divider()
if st.form_submit_button("✅ Submit Test Paper", type="primary"):
elapsed = int(time.time() - st.session_state.quiz_start_time)
pos, neg = (4, 1) if "+4" in marking else (1, 0)
total_marks = len(st.session_state.quiz_data) * pos
scored = 0
correct_q = 0
for i, q in enumerate(st.session_state.quiz_data):
if answers[i] is None:
st.warning(f"Q{i+1}: Unattempted (0 marks) — Answer: {q['correct_answer']}")
elif answers[i] == q["correct_answer"]:
scored += pos
correct_q += 1
st.success(f"Q{i+1}: Correct (+{pos}) — {q['explanation']}")
else:
scored -= neg
st.error(f"Q{i+1}: Incorrect (-{neg}) • Correct: {q['correct_answer']}\n\nSolution: {q['explanation']}")
acc = (correct_q / len(st.session_state.quiz_data)) * 100
st.session_state.tests_taken += 1
st.session_state.accuracy_list.append(acc)
st.session_state.xp += max(10, scored * 5)
r1, r2, r3 = st.columns(3)
r1.metric("Total Score", f"{scored} / {total_marks}")
r2.metric("Accuracy", f"{acc:.0f}%")
r3.metric("Time Taken", f"{elapsed} sec")
st.balloons()
# 3. FORMULA & REVISION FLASHCARDS
with tab_cards:
st.subheader("🗂️ Quick Revision Flashcards")
if st.button("🃏 Generate 6 Revision Cards"):
res = client.beta.chat.completions.parse(
model=MODEL,
messages=[{"role": "user", "content": f"Create 6 concise formula/concept flashcards in {language} for {batch} from:\n{st.session_state.study_content}"}],
response_format=FlashcardDeck
)
st.session_state.flashcards = json.loads(res.choices[0].message.content)["cards"]
if st.session_state.flashcards:
cols = st.columns(2)
for i, card in enumerate(st.session_state.flashcards):
with cols[i % 2].container(border=True):
st.markdown(f"⚡ {card['front']}")
with st.expander("Tap to Flip Answer"):
st.write(card["back"])
# 4. 24/7 DOUBT COUNTER
with tab_doubt:
st.subheader("🙋‍♂️ 24/7 Faculty Doubt Counter")
for m in st.session_state.chat_history:
st.chat_message(m["role"]).markdown(m["content"])
if doubt := st.chat_input("Ask any step-by-step doubt from this chapter..."):
st.session_state.chat_history.append({"role": "user", "content": doubt})
st.chat_message("user").markdown(doubt)
reply = ask_ai(f"You are a senior {batch} faculty solving a student's doubt step-by-step in {language}. Context:\n{st.session_state.study_content}\nDoubt: {doubt}")
st.session_state.chat_history.append({"role": "assistant", "content": reply})
st.chat_message("assistant").markdown(reply
