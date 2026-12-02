# Extracts plain text from an uploaded resume file
import io
import re

ALLOWED_EXTENSIONS = {'pdf', 'txt'}
MAX_TEXT_CHARS = 50000  # Resumes are short; cap to keep DB rows small


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _clean(text):
    # Collapse the odd whitespace that PDF extraction produces
    text = text.replace('\x00', ' ')
    text = re.sub(r'[ \t\r\f\v]+', ' ', text)
    text = re.sub(r'\n\s*\n+', '\n', text)
    return text.strip()[:MAX_TEXT_CHARS]


def extract_text(file_bytes, filename):
    """Return the text inside a resume. Raises ValueError if it can't be read."""
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

    if ext == 'txt':
        return _clean(file_bytes.decode('utf-8', errors='ignore'))

    if ext == 'pdf':
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError('PDF support needs the "pypdf" package (pip install pypdf)')
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            pages = [page.extract_text() or '' for page in reader.pages]
        except Exception as err:
            raise ValueError(f'Could not read PDF: {err}')
        text = _clean('\n'.join(pages))
        if not text:
            raise ValueError('No text found in PDF (is it a scanned image?)')
        return text

    raise ValueError('Only PDF and TXT resumes are supported')
