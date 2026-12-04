import streamlit as st
import backend as db

st.set_page_config(page_title="Smart Notes", page_icon="📝", layout="wide")
USER_ID = 1   # single demo user for now; login comes later

@st.cache_resource(show_spinner="Loading language model...")
def setup():
    db.init_db()
    db.get_model()
    return True

setup()

st.title("📝 Smart Notes")
st.caption("Notes with semantic search: find notes by meaning, not just exact words.")

with st.sidebar:
    st.header("Tools")
    if st.button("Re-index all notes"):
        with st.spinner("Indexing..."):
            n = db.reindex_all()
        st.success(f"Re-indexed {n} notes")
    st.write(f"Total notes: **{len(db.list_notes(USER_ID))}**")

tab_search, tab_add, tab_notes = st.tabs(["🔍 Search", "➕ Add note", "📚 My notes"])

# ---------------- Search ----------------
with tab_search:
    query = st.text_input("Search your notes", placeholder="e.g. study for test, things I need to pay")
    c1, c2, c3 = st.columns([2, 1, 1])
    mode = c1.radio("Mode", ["Semantic", "Keyword", "Compare both"], horizontal=True)
    top_k = c2.slider("Max results", 1, 10, 5)
    min_score = c3.slider("Min similarity", 0.0, 0.8, 0.15, 0.05)

    def show_semantic(results):
        results = [r for r in results if r["score"] >= min_score]
        if not results:
            st.info("No semantically similar notes found.")
        for r in results:
            with st.container(border=True):
                st.markdown(f"**{r['title']}**  ·  similarity `{r['score']:.2f}`")
                st.write(r["chunk_text"])

    def show_keyword(results):
        if not results:
            st.info("No exact keyword matches.")
        for r in results[:top_k]:
            with st.container(border=True):
                st.markdown(f"**{r['title']}**")
                st.write(r["content"])

    if query.strip():
        if mode == "Semantic":
            show_semantic(db.semantic_search(USER_ID, query, top_k))
        elif mode == "Keyword":
            show_keyword(db.keyword_search(USER_ID, query))
        else:
            left, right = st.columns(2)
            with left:
                st.subheader("Keyword")
                show_keyword(db.keyword_search(USER_ID, query))
            with right:
                st.subheader("Semantic")
                show_semantic(db.semantic_search(USER_ID, query, top_k))

# ---------------- Add ----------------
with tab_add:
    with st.form("add_form", clear_on_submit=True):
        title = st.text_input("Title")
        content = st.text_area("Content", height=200)
        if st.form_submit_button("Save note"):
            if title.strip() and content.strip():
                with st.spinner("Saving and indexing..."):
                    db.add_note_indexed(USER_ID, title.strip(), content.strip())
                st.success("Note saved and indexed.")
            else:
                st.warning("Please enter both a title and content.")

# ---------------- My notes ----------------
with tab_notes:
    notes = db.list_notes(USER_ID)
    if not notes:
        st.info("No notes yet. Add one in the 'Add note' tab.")
    for n in notes:
        with st.expander(f"{n['title']}  ·  {n['updated_at'][:16]}"):
            with st.form(f"edit_{n['id']}"):
                new_title = st.text_input("Title", n["title"], key=f"t_{n['id']}")
                new_content = st.text_area("Content", n["content"], height=150, key=f"c_{n['id']}")
                b1, b2 = st.columns(2)
                save = b1.form_submit_button("Save changes")
                delete = b2.form_submit_button("Delete note")
            if save:
                db.update_note_indexed(n["id"], USER_ID, new_title.strip(), new_content.strip())
                st.rerun()
            if delete:
                db.delete_note(n["id"], USER_ID)
                st.rerun()
