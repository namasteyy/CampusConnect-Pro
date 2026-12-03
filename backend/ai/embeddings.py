# Turns text into vectors so we can compare resumes and job descriptions.
#
# Two backends:
#   1. "sentence-transformers" (all-MiniLM-L6-v2) - real semantic embeddings.
#      Used automatically if the package is installed (pip install sentence-transformers).
#   2. "hashing" - a dependency-free TF-style hashed bag of words + bigrams.
#      Less smart, but works offline with zero setup, so the feature never breaks.
#
# Force a backend with the env var AI_EMBEDDING_BACKEND=hashing|sentence-transformers.
import hashlib
import json
import math
import os
import re

ST_MODEL_NAME = os.environ.get('AI_EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
HASH_DIMS = 1024
HASH_MODEL_NAME = f'hashing-v1-{HASH_DIMS}'

_STOPWORDS = set("""
a an the and or but if of to in on for with at by from as is are was were be been being this that these those
it its we our you your they their i me my he she his her them will would can could should may might must do does
did done have has had having not no yes so than then there here what which who whom whose when where why how all any
each few more most other some such only own same too very just also into over under about above below up down out
off again further once etc using use used work working worked experience years year role job candidate candidates
team company looking strong good knowledge skills skill ability required requirements preferred plus must
""".split())

_model = None          # cached sentence-transformers model
_backend = None        # resolved backend name


def _tokens(text):
    words = re.findall(r'[a-z0-9][a-z0-9+#./-]*', (text or '').lower())
    return [w.strip('./-') for w in words if w.strip('./-') and w not in _STOPWORDS and len(w) > 1]


def _hash_embed(text):
    tokens = _tokens(text)
    features = tokens + [f'{a}_{b}' for a, b in zip(tokens, tokens[1:], strict=False)]
    counts = {}
    for f in features:
        digest = hashlib.md5(f.encode('utf-8')).digest()
        idx = int.from_bytes(digest[:4], 'little') % HASH_DIMS
        sign = 1.0 if digest[4] % 2 == 0 else -1.0  # signed hashing reduces collision bias
        counts[idx] = counts.get(idx, 0.0) + sign
    vec = [0.0] * HASH_DIMS
    for idx, c in counts.items():
        vec[idx] = math.copysign(1 + math.log(abs(c)), c) if c else 0.0  # sublinear tf
    return _normalize(vec)


def _normalize(vec):
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def _resolve_backend():
    global _backend, _model
    if _backend:
        return _backend
    wanted = os.environ.get('AI_EMBEDDING_BACKEND', 'auto').lower()
    if wanted in ('auto', 'sentence-transformers'):
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(ST_MODEL_NAME)
            _backend = 'sentence-transformers'
            return _backend
        except Exception as err:  # not installed, or model download failed
            if wanted == 'sentence-transformers':
                print(f'[ai] sentence-transformers unavailable ({err}); falling back to hashing')
    _backend = 'hashing'
    return _backend


def model_name():
    return ST_MODEL_NAME if _resolve_backend() == 'sentence-transformers' else HASH_MODEL_NAME


def embed(text):
    """Return a unit-length vector (list of floats) for the text."""
    if _resolve_backend() == 'sentence-transformers':
        vec = _model.encode(text or '', normalize_embeddings=True)
        return [float(v) for v in vec]
    return _hash_embed(text)


def cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))  # vectors are already normalized


# --- Storage helpers: vectors live in a TEXT column as JSON, tagged with the model ---

def serialize(vec):
    return json.dumps({'model': model_name(), 'vector': [round(v, 6) for v in vec]})


def deserialize(raw):
    """Return the stored vector, or None if missing / made by a different model."""
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if data.get('model') != model_name():
        return None
    return data.get('vector')


def similarity_range():
    """Typical (low, high) cosine values for unrelated vs. strongly related texts,
    used to stretch raw cosine into a friendlier 0-1 score."""
    if _resolve_backend() == 'sentence-transformers':
        return 0.15, 0.65
    return 0.0, 0.35
