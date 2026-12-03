# A small skill dictionary used to explain matches ("you have Python, missing Docker").
# Each canonical skill maps to the spellings we look for in text.
import re

SKILL_ALIASES = {
    # Programming languages
    'Python': ['python'],
    'Java': ['java'],
    'C++': ['c++', 'cpp'],
    'C': ['c programming', 'c language'],
    'C#': ['c#', 'csharp'],
    'JavaScript': ['javascript', 'js', 'es6'],
    'TypeScript': ['typescript'],
    'Go': ['golang'],
    'Rust': ['rust'],
    'Kotlin': ['kotlin'],
    'Swift': ['swift'],
    'R': ['r programming', 'r language'],
    'MATLAB': ['matlab'],
    'SQL': ['sql', 'mysql', 'postgresql', 'postgres', 'sqlite', 'pl/sql'],
    'Bash': ['bash', 'shell scripting'],
    # Web / backend
    'HTML': ['html', 'html5'],
    'CSS': ['css', 'css3', 'tailwind', 'bootstrap'],
    'React': ['react', 'reactjs', 'react.js'],
    'Vue': ['vue', 'vuejs', 'vue.js'],
    'Angular': ['angular'],
    'Node.js': ['nodejs', 'node.js', 'express.js', 'expressjs'],
    'Django': ['django'],
    'Flask': ['flask'],
    'FastAPI': ['fastapi'],
    'Spring': ['spring boot', 'springboot', 'spring framework'],
    'REST APIs': ['rest api', 'rest apis', 'restful', 'api development'],
    'GraphQL': ['graphql'],
    'MongoDB': ['mongodb', 'mongo'],
    'Redis': ['redis'],
    # Data / AI
    'Machine Learning': ['machine learning', 'ml'],
    'Deep Learning': ['deep learning', 'neural network', 'neural networks'],
    'NLP': ['nlp', 'natural language processing'],
    'Computer Vision': ['computer vision', 'opencv', 'image processing'],
    'LLMs': ['llm', 'llms', 'large language model', 'large language models', 'generative ai', 'genai', 'rag'],
    'TensorFlow': ['tensorflow', 'keras'],
    'PyTorch': ['pytorch', 'torch'],
    'scikit-learn': ['scikit-learn', 'sklearn', 'scikit learn'],
    'Pandas': ['pandas'],
    'NumPy': ['numpy'],
    'Data Analysis': ['data analysis', 'data analytics', 'analytics'],
    'Data Visualization': ['data visualization', 'tableau', 'power bi', 'powerbi', 'matplotlib'],
    'Statistics': ['statistics', 'statistical'],
    'Excel': ['excel', 'spreadsheets'],
    'Big Data': ['spark', 'pyspark', 'hadoop', 'big data'],
    # DevOps / cloud
    'Git': ['git', 'github', 'gitlab'],
    'Docker': ['docker'],
    'Kubernetes': ['kubernetes', 'k8s'],
    'AWS': ['aws', 'amazon web services', 'ec2', 's3'],
    'Azure': ['azure'],
    'GCP': ['gcp', 'google cloud'],
    'Linux': ['linux', 'unix'],
    'CI/CD': ['ci/cd', 'jenkins', 'github actions', 'continuous integration'],
    # CS fundamentals
    'Data Structures': ['data structures', 'dsa', 'algorithms'],
    'OOP': ['oop', 'object oriented', 'object-oriented'],
    'Operating Systems': ['operating systems', 'operating system'],
    'DBMS': ['dbms', 'database management'],
    'Computer Networks': ['computer networks', 'networking', 'tcp/ip'],
    'System Design': ['system design', 'distributed systems', 'microservices'],
    'Cybersecurity': ['cybersecurity', 'cyber security', 'information security', 'penetration testing'],
    # Mobile
    'Android': ['android'],
    'iOS': ['ios'],
    'Flutter': ['flutter', 'dart'],
    # Core engineering
    'AutoCAD': ['autocad'],
    'SolidWorks': ['solidworks'],
    'ANSYS': ['ansys'],
    'Embedded Systems': ['embedded systems', 'embedded', 'microcontroller', 'arduino', 'raspberry pi'],
    'VLSI': ['vlsi', 'verilog', 'vhdl'],
    'PLC': ['plc', 'scada'],
    'Power Systems': ['power systems'],
    'Structural Analysis': ['structural analysis', 'staad'],
    # Business / soft skills
    'Communication': ['communication', 'communication skills'],
    'Teamwork': ['teamwork', 'team player', 'collaboration'],
    'Leadership': ['leadership'],
    'Problem Solving': ['problem solving', 'problem-solving'],
    'Agile': ['agile', 'scrum', 'kanban'],
    'Marketing': ['marketing', 'digital marketing', 'seo'],
    'Finance': ['finance', 'financial analysis', 'accounting'],
    'Sales': ['sales', 'business development'],
    'Project Management': ['project management', 'jira'],
}


def _alias_pattern(alias):
    # Word boundaries that also work for things like "c++", "c#", "ci/cd", "node.js"
    return re.compile(r'(?<![a-z0-9+#])' + re.escape(alias) + r'(?![a-z0-9+#])')


_PATTERNS = [(skill, _alias_pattern(alias))
             for skill, aliases in SKILL_ALIASES.items()
             for alias in aliases]


def extract_skills(text):
    """Return a sorted list of canonical skills mentioned in the text."""
    if not text:
        return []
    lowered = text.lower()
    found = {skill for skill, pattern in _PATTERNS if pattern.search(lowered)}
    return sorted(found)
