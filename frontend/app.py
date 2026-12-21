"""Streamlit chat UI.  Run: streamlit run frontend/app.py"""
import uuid

import requests
import streamlit as st

API = "http://localhost:8000"
POSTER = "https://image.tmdb.org/t/p/w342"
TMDB_ATTRIBUTION = "This product uses the TMDB API but is not endorsed or certified by TMDB."

st.set_page_config(page_title="CineMind", page_icon="🎬", layout="wide")
st.title("🎬 CineMind")
st.caption("Tell me what you feel like watching.")

with st.sidebar:
    user_id = st.number_input("User ID (MovieLens)", min_value=1, value=1, step=1)
    if st.button("New chat"):
        st.session_state.clear()
        st.rerun()
    st.divider()
    st.caption(TMDB_ATTRIBUTION)

st.session_state.setdefault("session_id", str(uuid.uuid4()))
st.session_state.setdefault("history", [])  # list of {"role", "text", "movies", "fallback"}


def show_cards(movies, key_prefix):
    cols = st.columns(min(4, max(1, len(movies))))
    for i, m in enumerate(movies):
        with cols[i % len(cols)]:
            if m.get("poster_path"):
                st.image(POSTER + m["poster_path"], use_container_width=True)
            st.markdown(f"**{m['title']}**")
            meta_parts = [m.get("genres") or ""]
            if m.get("runtime"):
                meta_parts.append(f"{m['runtime']}m")
            meta_parts.append(f"⭐ {m.get('avg_rating', '-')}")
            st.caption(" • ".join(p for p in meta_parts if p))
            if m.get("overview"):
                ov = m["overview"]
                st.caption(ov[:120] + ("..." if len(ov) > 120 else ""))
            c1, c2 = st.columns(2)
            for label, liked, col in [("👍", True, c1), ("👎", False, c2)]:
                if col.button(label, key=f"{key_prefix}-{m['movie_id']}-{label}"):
                    try:
                        r = requests.post(
                            f"{API}/feedback",
                            json={"user_id": int(user_id), "movie_id": m["movie_id"], "liked": liked},
                            timeout=10,
                        )
                        r.raise_for_status()
                        st.toast("Feedback saved — future recommendations updated")
                    except Exception as e:
                        st.error(f"Could not save feedback: {e}")


for idx, turn in enumerate(st.session_state.history):
    with st.chat_message(turn["role"]):
        if turn.get("fallback"):
            st.warning(turn["text"])
        else:
            st.write(turn["text"])
        if turn.get("movies"):
            show_cards(turn["movies"], f"h{idx}")

if prompt := st.chat_input("e.g. a feel-good movie like Interstellar, under 2 hours"):
    st.session_state.history.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.write(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                r = requests.post(
                    f"{API}/chat",
                    json={
                        "user_id": int(user_id),
                        "session_id": st.session_state.session_id,
                        "message": prompt,
                    },
                    timeout=120,
                )
                r.raise_for_status()
                data = r.json()
            except Exception:
                data = {
                    "reply": "Could not reach CineMind API. Make sure `uvicorn api.main:app` is running on port 8000.",
                    "movies": [],
                    "fallback": True,
                }
        st.session_state.history.append(
            {"role": "assistant", "text": data["reply"], "movies": data.get("movies", []), "fallback": data.get("fallback", False)}
        )
        if data.get("fallback"):
            st.warning(data["reply"])
        else:
            st.write(data["reply"])
        if data.get("movies"):
            show_cards(data["movies"], f"h{len(st.session_state.history) - 1}")
        elif not data.get("fallback"):
            st.info("No matching movies found. Try relaxing your filters.")

st.divider()
st.caption(TMDB_ATTRIBUTION)
