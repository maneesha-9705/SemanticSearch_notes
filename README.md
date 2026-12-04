# SemanticSearch_notes
Smart Notes is a notes app where search works by meaning, not exact words: searching "study for test" finds a note titled "Exam prep" even though they share no words.<br>
• Problem: keyword search (SQL LIKE) only matches literal text, so related notes with different wording are missed.<br>
• Solution: a sentence-transformer model turns every note chunk into a vector (embedding). Search queries become vectors too, and the closest vectors win.<br>
• Model: all-MiniLM-L6-v2, a small encoder transformer that outputs 384-number vectors and runs on CPU.<br>
• Storage: SQLite, with embeddings kept as BLOBs next to the notes.<br>
• Interface: Streamlit, with tabs for Search, Add note and My notes, plus a "Compare both" mode that shows keyword and semantic results side by side.<br>
• Status: working prototype for one demo user (id 1). Login, backups and evaluation are still to do.<br>
