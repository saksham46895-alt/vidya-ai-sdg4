import streamlit as st
import fitz
import json
import io
from gtts import gTTS
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

st.set_page_config(page_title="VidyaAI - SDG 4 Education Suite", page_icon="🎓", layout="wide")

for key, default in [("study_content", ""), ("quiz_data", None), ("flashcards", None), ("score_history", []), ("chat_history", [])]:
    if key not in st.session_state:
        st.session_state[key] = default

SYLLABUS = {
    "Classes 1 - 5 (Primary)": {
        "Subjects": ["English", "Hindi", "Mathematics", "EVS", "General Knowledge"],
        "Topics": ["Parts of a Plant", "Basic Fractions", "Our Solar System", "Water Cycle"]
    },
    "Classes 6 - 8 (Middle)": {
        "Subjects": ["Science", "Mathematics", "Social Science", "English", "Computer Science"],
        "Topics": ["Photosynthesis", "Algebraic Expressions", "Indian Constitution", "Light & Reflection"]
    },
    "Classes 9 - 10 (Secondary)": {
        "Subjects": ["Science", "Mathematics", "Social Science", "English", "IT"],
        "Topics": ["Chemical Reactions", "Trigonometry Basics", "Nationalism in India", "Electricity"]
    },
    "Classes 11 - 12 (Senior Secondary)": {
        "Subjects": ["Physics", "Chemistry", "Biology", "Mathematics", "Computer Science", "Economics", "Accountancy", "History"],
        "Topics": ["Electrostatics", "Organic Chemistry", "Genetics & Evolution", "Calculus: Derivatives", "Macroeconomics & GDP"]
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

def extract_pdf_text(pdf_file):
    doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
    return "\n".join([page.get_text() for page in doc])

def generate_audio(text, lang_code="en"):
    tts = gTTS(text=text[:1500], lang=lang_code, slow=False)
    mp3_fp = io.BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    return mp3_fp

with st.sidebar:
    st.title("🎓 VidyaAI (SDG 4)")
    api_key = st.text_input("🔑 Gemini API Key", type="password")
    st.divider()
    grade_level = st.selectbox("Class Level", list(SYLLABUS.keys()))
    subject = st.selectbox("Subject", SYLLABUS[grade_level]["Subjects"])
    difficulty = st.select_slider("Quiz Difficulty", ["Easy (Foundational)", "Medium (Board Exam)", "Hard (Competitive)"], value="Medium (Board Exam)")
    lang_map = {"English": "en", "Hindi": "hi", "Bengali": "bn", "Tamil": "ta", "Marathi": "mr"}
    language = st.selectbox("Language", list(lang_map.keys()))
    st.divider()
    if st.session_state.score_history:
        st.metric("Quizzes Done", len(st.session_state.score_history))
        st.metric("Avg Score", f"{sum(st.session_state.score_history)/len(st.session_state.score_history):.1f}%")

st.title("🌍 SDG 4: AI Adaptive Learning & Syllabus Platform")
if not api_key:
    st.warning("👈 Enter your Gemini API Key in the sidebar to begin.")
    st.stop()

client = genai.Client(api_key=api_key)
mode = st.radio("Study Mode:", ["📚 Class Syllabus & Topics", "📄 Upload PDF Notes"], horizontal=True)

if mode == "📚 Class Syllabus & Topics":
    c1, c2 = st.columns([2, 1])
    custom_topic = c1.text_input(f"Enter {subject} topic:")
    quick_topic = c2.selectbox("Or choose sample topic:", ["(Custom)"] + SYLLABUS[grade_level]["Topics"])
    topic = custom_topic.strip() or (quick_topic if quick_topic != "(Custom)" else "")
    if st.button("🚀 Load Lesson", type="primary") and topic:
        with st.spinner("Generating NCERT-aligned lesson..."):
            prompt = f"Create a structured lesson for {grade_level}, Subject: {subject}, Topic: {topic}, Difficulty: {difficulty}, Language: {language}. Include Core Concepts, Real-world Analogy, Key Formulas/Rules, and 2 Solved Examples."
            st.session_state.study_content = client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text
            st.session_state.quiz_data = None
            st.session_state.flashcards = None
            st.session_state.chat_history = []
else:
    pdf = st.file_uploader("Upload PDF", type="pdf")
    if pdf and st.button("📖 Process PDF", type="primary"):
        st.session_state.study_content = extract_pdf_text(pdf)[:25000]
        st.session_state.quiz_data = None
        st.session_state.flashcards = None
        st.session_state.chat_history = []
        st.success("PDF Loaded!")

if st.session_state.study_content:
    t1, t2, t3, t4 = st.tabs(["📖 Lesson & Audio", "🧠 Adaptive Quiz", "🗂️ Flashcards", "🤖 AI Tutor"])
    with t1:
        if st.button("🔊 Listen to Audio"):
            st.audio(generate_audio(st.session_state.study_content, lang_map[language]), format="audio/mp3")
        if mode == "📄 Upload PDF Notes" and st.button("✨ Summarize PDF"):
            res = client.models.generate_content(model="gemini-2.5-flash", contents=f"Summarize for {grade_level} at {difficulty} level in {language}:\n{st.session_state.study_content}")
            st.markdown(res.text)
        else:
            st.markdown(st.session_state.study_content)

    with t2:
        num_q = st.slider("Questions", 3, 10, 5)
        if st.button("🎲 Generate Quiz"):
            with st.spinner("Creating quiz..."):
                res = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"Generate {num_q} {difficulty} MCQs in {language} for {grade_level} from:\n{st.session_state.study_content}",
                    config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=QuizList)
                )
                st.session_state.quiz_data = json.loads(res.text)["questions"]
        if st.session_state.quiz_data:
            with st.form("quiz"):
                ans = {i: st.radio(f"Q{i+1}. {q['question']}", q["options"], key=f"q_{i}") for i, q in enumerate(st.session_state.quiz_data)}
                if st.form_submit_button("✅ Grade Quiz", type="primary"):
                    score = 0
                    for i, q in enumerate(st.session_state.quiz_data):
                        if ans[i] == q["correct_answer"]:
                            score += 1
                            st.success(f"Q{i+1} Correct! {q['explanation']}")
                        else:
                            st.error(f"Q{i+1} Wrong. Answer: {q['correct_answer']} — {q['explanation']}")
                    pct = (score / len(st.session_state.quiz_data)) * 100
                    st.session_state.score_history.append(pct)
                    st.metric("Score", f"{score}/{len(st.session_state.quiz_data)} ({pct:.0f}%)")

    with t3:
        if st.button("🃏 Generate 6 Flashcards"):
            res = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Create 6 flashcards in {language} for {grade_level} from:\n{st.session_state.study_content}",
                config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=FlashcardDeck)
            )
            st.session_state.flashcards = json.loads(res.text)["cards"]
        if st.session_state.flashcards:
            cols = st.columns(2)
            for i, c in enumerate(st.session_state.flashcards):
                with cols[i % 2].container(border=True):
                    st.markdown(f"**💡 {c['front']}**")
                    with st.expander("Reveal Answer"):
                        st.write(c["back"])

    with t4:
        for m in st.session_state.chat_history:
            st.chat_message(m["role"]).markdown(m["content"])
        if q := st.chat_input("Ask a doubt..."):
            st.session_state.chat_history.append({"role": "user", "content": q})
            st.chat_message("user").markdown(q)
            ans = client.models.generate_content(model="gemini-2.5-flash", contents=f"Help a {grade_level} student in {language} using:\n{st.session_state.study_content}\nQuestion: {q}").text
            st.session_state.chat_history.append({"role": "assistant", "content": ans})
            st.chat_message("assistant").markdown(ans)
    api_key = st.secrets.get("GEMINI_API_KEY") or st.text_input("🔑 Gemini API Key", type="password")

