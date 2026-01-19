import streamlit as st
import requests
import streamlit.components.v1 as components
from deep_translator import GoogleTranslator

# --- PAGE CONFIG ---
st.set_page_config(page_title="PlantDoc AI Assistant", layout="wide", page_icon="🌿")

# Initialize Session States for smooth UI transitions
if 'token' not in st.session_state:
    st.session_state.token = None
if 'user' not in st.session_state:
    st.session_state.user = None
if 'last_result' not in st.session_state:
    st.session_state.last_result = None
if 'show_camera' not in st.session_state:
    st.session_state.show_camera = False

BASE_URL = "http://127.0.0.1:8000"


# --- HELPER ENGINES ---

def translate_content(text, target_lang):
    """Translates diagnosis info into the chosen language"""
    if not text or target_lang == "en":
        return text
    try:
        return GoogleTranslator(source='auto', target=target_lang).translate(text)
    except Exception:
        return text


def speak_text(text, voice_code):
    """Voice Assistant: JavaScript Bridge for browser speech"""
    clean_text = text.replace('"', '').replace("'", "").replace("\n", " ")
    js_code = f"""
    <script>
    (function() {{
        window.speechSynthesis.cancel();
        var msg = new SpeechSynthesisUtterance("{clean_text}");
        msg.lang = '{voice_code}';
        msg.rate = 1.0;
        window.speechSynthesis.speak(msg);
    }})();
    </script>
    """
    components.html(js_code, height=0)


def get_headers():
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


# --- UI PAGES ---

def login_page():
    st.title("🌿 PlantDoc AI")
    st.subheader("Login or Sign Up to access AI Diagnosis")

    col1, _ = st.columns([1, 1])
    with col1:
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        c1, c2 = st.columns(2)
        with c1:
            if st.button("Login", type="primary", use_container_width=True):
                login_payload = {"username": email, "password": password}
                response = requests.post(f"{BASE_URL}/auth/jwt/login", data=login_payload)
                if response.status_code == 200:
                    st.session_state.token = response.json()["access_token"]
                    # Fetch user info safely
                    user_info = requests.get(f"{BASE_URL}/auth/me", headers=get_headers())
                    st.session_state.user = user_info.json()
                    st.rerun()
                else:
                    st.error("Login failed. Check your email or password.")
        with c2:
            if st.button("Sign Up", use_container_width=True):
                if "@" not in email:
                    st.warning("Enter a valid email.")
                else:
                    signup_payload = {
                        "email": email, "password": password,
                        "is_active": True, "is_superuser": False, "is_verified": False
                    }
                    response = requests.post(f"{BASE_URL}/auth/register", json=signup_payload)
                    if response.status_code == 201:
                        st.success("Account created! Now click Login.")
                    else:
                        st.error("Sign up failed (User may exist).")


def upload_page():
    st.title("📸 AI Diagnosis Assistant")

    # 1. Language Selection
    LANG_MAP = {
        "English": ["en", "en-US"],
        "Hindi (हिन्दी)": ["hi", "hi-IN"],
        "Telugu (తెలుగు)": ["te", "te-IN"],
        "Tamil (தமிழ்)": ["ta", "ta-IN"],
        "Spanish (Español)": ["es", "es-ES"]
    }
    selected_lang = st.selectbox("Choose Language", list(LANG_MAP.keys()))
    t_code, v_code = LANG_MAP[selected_lang]

    # 2. Compact Image Input
    st.write("### 🌿 Select Image")
    col_up, col_cam = st.columns([3, 1])

    uploaded_file = None
    camera_photo = None

    with col_up:
        uploaded_file = st.file_uploader("Upload from gallery", type=['jpg', 'jpeg', 'png'],
                                         label_visibility="collapsed")

    with col_cam:
        if st.button("📸 Camera", use_container_width=True):
            st.session_state.show_camera = not st.session_state.show_camera

    if st.session_state.show_camera:
        camera_photo = st.camera_input("Take on-spot photo")

    # Final Image Selection logic
    active_img = camera_photo if camera_photo is not None else uploaded_file

    if active_img:
        st.image(active_img, caption="Ready for analysis", width=300)
        caption = st.text_input("Notes (Optional)")

        if st.button("Analyze & Save Results", type="primary"):
            with st.spinner("🤖 AI analyzing leaf..."):
                # Handle filename for camera vs gallery
                fname = "camera_capture.jpg" if camera_photo else active_img.name

                files = {"file": (fname, active_img.getvalue(), "image/jpeg")}
                data = {"caption": caption}

                response = requests.post(f"{BASE_URL}/upload", files=files, data=data, headers=get_headers())

                if response.status_code == 200:
                    st.session_state.last_result = response.json()
                    st.session_state.show_camera = False  # Hide camera after success
                    st.balloons()
                else:
                    st.error("Upload failed. Is your FastAPI backend running?")

    # 3. Display Results & Voice Controls
    if st.session_state.last_result:
        res = st.session_state.last_result

        disease = translate_content(res['prediction'], t_code)
        cure = translate_content(res.get('cure', 'No remedy found.'), t_code)
        chem = translate_content(res.get('chemical', 'None required.'), t_code)

        st.markdown(f"## **Diagnosis: {disease}**")

        res_col1, res_col2 = st.columns(2)
        with res_col1:
            st.info(f"🩺 **Remedy:**\n{cure}")
        with res_col2:
            st.warning(f"🧪 **Chemical Info:**\n{chem}")

        st.write("---")
        vcol1, vcol2 = st.columns([1, 4])
        with vcol1:
            if st.button("🔊 Read Out"):
                speech_text = f"Diagnosis is {disease}. Remedy: {cure}. Chemical control: {chem}"
                speak_text(speech_text, v_code)
        with vcol2:
            if st.button("🛑 Stop Voice"):
                components.html("<script>window.speechSynthesis.cancel();</script>", height=0)


def feed_page():
    st.title("🏠 Community History")
    response = requests.get(f"{BASE_URL}/feed", headers=get_headers())
    if response.status_code == 200:
        posts = response.json().get("posts", [])
        for post in posts:
            with st.expander(f"📍 {post['disease_type'].upper()} - {post['created_at'][:10]}"):
                st.image(post['url'], width=350)
                st.write(f"**Notes:** {post['caption']}")


# --- ROUTING ---
if st.session_state.user:
    u_email = st.session_state.user.get('email', 'User')
    st.sidebar.title("🌿 PlantDoc AI")
    st.sidebar.write(f"Logged in: **{u_email}**")

    choice = st.sidebar.radio("Menu", ["Diagnose", "History"])

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.session_state.token = None
        st.session_state.last_result = None
        st.rerun()

    if choice == "Diagnose":
        upload_page()
    else:
        feed_page()
else:
    login_page()