# AI helpers for the placement portal:
# - resume_parser: pulls plain text out of uploaded resumes (PDF / TXT)
# - skills: finds known technical / soft skills inside any text
# - embeddings: turns text into vectors (sentence-transformers, or a built-in fallback)
# - matching: scores how well a student fits a drive (semantic + skill overlap)
