import streamlit as st
import sqlite3
import base64
import os
from collections import Counter
from pymongo import MongoClient
from pymongo.errors import PyMongoError

# ---------------- CONFIG ----------------
BOT_NAME = "College Assistant"
ADMIN_PASSWORD = st.secrets["ADMIN_PASSWORD"]  # 🔐 secure
LOGO_PATH = "download.jpg"

# ---------------- DATABASE ----------------
# SQLite
conn = sqlite3.connect("database.db", check_same_thread=False, timeout=10)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS faq
             (id INTEGER PRIMARY KEY AUTOINCREMENT,
              question TEXT UNIQUE,
              answer TEXT)''')

c.execute('''CREATE TABLE IF NOT EXISTS unknown_queries
             (id INTEGER PRIMARY KEY AUTOINCREMENT,
              question TEXT UNIQUE)''')

conn.commit()

# MongoDB (🔐 from secrets)
MONGO_URI = st.secrets["MONGO_URI"]

try:
    mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = mongo_client["chatbot_db"]
    faq_collection = db["faq"]
    unknown_collection = db["unknown_queries"]
    mongo_client.server_info()
except PyMongoError:
    faq_collection = None
    unknown_collection = None

# ---------------- FUNCTIONS ----------------
def clean_text(text):
    return text.lower().strip().replace("?", "")

def get_answer(user_input):
    user_input = clean_text(user_input)
    stop_words = {"what","is","the","are","me","tell","about","please"}
    user_words = set(user_input.split()) - stop_words

    # MongoDB
    if faq_collection is not None:
        try:
            rows = list(faq_collection.find({}, {"question":1, "answer":1}))
            best_match = None
            max_score = 0
            for r in rows:
                db_words = set(clean_text(r["question"]).split())
                score = len(user_words & db_words)
                if score > max_score and score >= 1:
                    max_score = score
                    best_match = r["answer"]
            if best_match:
                return best_match
        except:
            pass

    # SQLite fallback
    try:
        c.execute("SELECT question, answer FROM faq")
        rows = c.fetchall()
        best_match = None
        max_score = 0
        for q, a in rows:
            db_words = set(clean_text(q).split())
            score = len(user_words & db_words)
            if score > max_score and score >= 1:
                max_score = score
                best_match = a
        return best_match
    except:
        return None

def store_unknown(q):
    q_clean = clean_text(q)

    if unknown_collection is not None:
        try:
            unknown_collection.update_one(
                {"question": q_clean},
                {"$setOnInsert": {"question": q_clean}},
                upsert=True
            )
        except:
            pass

    try:
        c.execute("INSERT OR IGNORE INTO unknown_queries (question) VALUES (?)", (q_clean,))
        conn.commit()
    except:
        pass

def get_unknown():
    if unknown_collection is not None:
        try:
            return list(unknown_collection.find())
        except:
            pass
    try:
        c.execute("SELECT * FROM unknown_queries")
        return c.fetchall()
    except:
        return []

def add_faq(q, a):
    q_clean = clean_text(q)

    if faq_collection is not None:
        try:
            faq_collection.update_one(
                {"question": q_clean},
                {"$set": {"answer": a}},
                upsert=True
            )
        except:
            pass

    try:
        c.execute("INSERT OR REPLACE INTO faq (question, answer) VALUES (?, ?)", (q_clean, a))
        conn.commit()
        return True
    except:
        return False

def delete_unknown(q_id, q_text=None):
    if unknown_collection is not None and q_text:
        try:
            unknown_collection.delete_one({"question": q_text})
        except:
            pass
    try:
        c.execute("DELETE FROM unknown_queries WHERE id=?", (q_id,))
        conn.commit()
    except:
        pass

def get_faq():
    if faq_collection is not None:
        try:
            return list(faq_collection.find())
        except:
            pass
    try:
        c.execute("SELECT * FROM faq")
        return c.fetchall()
    except:
        return []

def update_faq(q_id, new_ans, q_text=None):
    if faq_collection is not None and q_text:
        try:
            faq_collection.update_one(
                {"question": q_text},
                {"$set": {"answer": new_ans}}
            )
        except:
            pass
    try:
        c.execute("UPDATE faq SET answer=? WHERE id=?", (new_ans, q_id))
        conn.commit()
    except:
        pass

def delete_faq(q_id, q_text=None):
    if faq_collection is not None and q_text:
        try:
            faq_collection.delete_one({"question": q_text})
        except:
            pass
    try:
        c.execute("DELETE FROM faq WHERE id=?", (q_id,))
        conn.commit()
    except:
        pass

# ---------------- PAGE ----------------
st.set_page_config(page_title=BOT_NAME, page_icon="🎓", layout="wide")

# ---------------- STYLE ----------------
st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #eef2ff, #f8fafc);
}
.chat-header { padding:18px; background:#ffffff; border-radius:14px; margin-bottom:15px; box-shadow:0 4px 12px rgba(0,0,0,0.08);}
.chat-header span { color:#000000 !important;}
.admin-title { font-family: 'Poppins', sans-serif; font-size:18px; font-weight:600; color:#ffffff;}
.msg-row { display:flex; gap:8px; margin-bottom:12px; }
.msg-row.user { flex-direction: row-reverse; }
.msg-bubble { max-width:70%; padding:12px; border-radius:14px; box-shadow:0 2px 6px rgba(0,0,0,0.05);}
.msg-row.bot .msg-bubble { background:#ffffff; color:#111827; border:1px solid #e5e7eb;}
.msg-row.user .msg-bubble { background:#2563eb; color:white; }
.stButton > button { border-radius:10px; height:45px; font-weight:bold;}
</style>
""", unsafe_allow_html=True)

# ---------------- HEADER ----------------
st.markdown(f"""
<div class="chat-header">
    <span style="font-size:24px;font-weight:bold;">🎓 {BOT_NAME}</span>
    <br><small style="color:green;">● Online</small>
</div>
""", unsafe_allow_html=True)

# ---------------- SIDEBAR ----------------
with st.sidebar:
    if os.path.exists(LOGO_PATH):
        with open(LOGO_PATH, "rb") as f:
            img = base64.b64encode(f.read()).decode()
        st.markdown(f"""
        <div style="text-align:center;">
            <img src="data:image/jpeg;base64,{img}" width="100" style="border-radius:50%;">
            <div style="margin-top:8px;font-weight:bold;">JACSICE</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("Quick Access")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Fees", use_container_width=True):
            st.session_state["quick"] = "what is the fees structure?"
        if st.button("Facilities", use_container_width=True):
            st.session_state["quick"] = "what facilities are available?"
    with col2:
        if st.button("Courses", use_container_width=True):
            st.session_state["quick"] = "what courses are available?"
        if st.button("Contact", use_container_width=True):
            st.session_state["quick"] = "what is the contact information?"

    st.markdown("---")
    st.markdown('<div class="admin-title">Admin</div>', unsafe_allow_html=True)

    if "admin_login" not in st.session_state:
        st.session_state.admin_login = False

    password_input = st.text_input("Enter Password", type="password")
    if st.button("Login", use_container_width=True):
        if password_input == ADMIN_PASSWORD:
            st.session_state.admin_login = True
            st.success("Login Successful")
        else:
            st.error("Wrong Password")

    if st.session_state.admin_login:
        with st.expander("Dashboard"):
            st.write(f"FAQs: {len(get_faq())}")
            st.write(f"Unknown: {len(get_unknown())}")

        with st.expander("Add New FAQ"):
            new_q = st.text_input("Question")
            new_a = st.text_area("Answer")
            if st.button("Add FAQ"):
                if new_q and new_a:
                    add_faq(new_q, new_a)
                    st.success("FAQ Added")

        with st.expander("Unknown Questions"):
            for q in get_unknown():
                q_text = q['question'] if isinstance(q, dict) else q[1]
                q_id = q['_id'] if isinstance(q, dict) else q[0]

                st.write(q_text)
                ans = st.text_area("Answer", key=f"u{q_id}")

                col1, col2 = st.columns(2)
                with col1:
                    if st.button("Add", key=f"a{q_id}"):
                        if ans:
                            add_faq(q_text, ans)
                            delete_unknown(q_id, q_text)
                            st.success("Added")
                with col2:
                    if st.button("Delete", key=f"d{q_id}"):
                        delete_unknown(q_id, q_text)
                        st.warning("Deleted")

# ---------------- CHAT ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []

def render(role, text):
    avatar = "🎓" if role == "bot" else "🧑‍🎓"
    text = text.replace("\n", "<br>")
    st.markdown(f"""
    <div class="msg-row {'user' if role=='user' else 'bot'}">
        <div>{avatar}</div>
        <div class="msg-bubble">{text}</div>
    </div>
    """, unsafe_allow_html=True)

for m in st.session_state.messages:
    render(m["role"], m["text"])

user_input = st.chat_input("Ask about college...")

if "quick" in st.session_state:
    user = st.session_state.pop("quick")
elif user_input:
    user = user_input
else:
    user = None

if user:
    st.session_state.messages.append({"role":"user","text":user})
    render("user", user)

    reply = get_answer(user)

    if not reply:
        reply = "I don't know this yet. Admin will update soon."
        store_unknown(user)

    st.session_state.messages.append({"role":"bot","text":reply})
    render("bot", reply)