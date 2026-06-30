"""
Skill taxonomy — canonical skill alias table.

A scoped-down version of the same pattern used by ESCO and O*NET taxonomies.
Maps variant spellings, abbreviations, and aliases to one canonical display name.
This ensures "JS", "javascript", "ECMAScript", and "ES6" all collapse into
"JavaScript" in the final output.
"""

# Maps lowercase alias → canonical display name
SKILL_ALIASES: dict[str, str] = {
    # JavaScript ecosystem
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ecmascript": "JavaScript",
    "es6": "JavaScript",
    "es2015": "JavaScript",
    "node": "Node.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "vue": "Vue.js",
    "vue.js": "Vue.js",
    "vuejs": "Vue.js",
    "angular": "Angular",
    "angularjs": "Angular",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "express": "Express.js",
    "express.js": "Express.js",
    "expressjs": "Express.js",
    "typescript": "TypeScript",
    "ts": "TypeScript",

    # Python ecosystem
    "python": "Python",
    "python3": "Python",
    "py": "Python",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scipy": "SciPy",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "tensorflow": "TensorFlow",
    "tf": "TensorFlow",
    "pytorch": "PyTorch",
    "torch": "PyTorch",
    "jupyter notebook": "Jupyter",
    "jupyter": "Jupyter",

    # Cloud & DevOps
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "Google Cloud",
    "google cloud": "Google Cloud",
    "google cloud platform": "Google Cloud",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "docker": "Docker",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "terraform": "Terraform",
    "ansible": "Ansible",
    "jenkins": "Jenkins",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "devops": "DevOps",
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",

    # Databases
    "sql": "SQL",
    "mysql": "MySQL",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "mongo": "MongoDB",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "dynamodb": "DynamoDB",
    "elasticsearch": "Elasticsearch",

    # Languages
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "ruby": "Ruby",
    "swift": "Swift",
    "kotlin": "Kotlin",
    "r": "R",
    "scala": "Scala",
    "shell": "Shell",
    "bash": "Shell",

    # Data & ML
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "dl": "Deep Learning",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "computer vision": "Computer Vision",
    "cv": "Computer Vision",
    "data science": "Data Science",
    "data engineering": "Data Engineering",
    "data analysis": "Data Analysis",
    "big data": "Big Data",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "kafka": "Apache Kafka",
    "apache kafka": "Apache Kafka",
    "hadoop": "Hadoop",
    "airflow": "Apache Airflow",

    # Web & API
    "html": "HTML",
    "css": "CSS",
    "rest": "REST",
    "restful": "REST",
    "rest api": "REST",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "websocket": "WebSocket",
    "websockets": "WebSocket",

    # Other
    "linux": "Linux",
    "unix": "Linux",
    "agile": "Agile",
    "scrum": "Scrum",
    "jira": "Jira",
}


def canonicalize_skill(raw_skill: str) -> str:
    """
    Map a raw skill name to its canonical form using the alias table.
    
    If no alias exists, the skill is title-cased and returned as-is.
    This ensures unknown skills are still presentable rather than dropped.
    
    Args:
        raw_skill: The raw skill string from any source.
        
    Returns:
        The canonical display name for the skill.
    """
    normalized = raw_skill.strip().lower()
    if normalized in SKILL_ALIASES:
        return SKILL_ALIASES[normalized]
    # Unknown skill — title-case it for consistent display
    return raw_skill.strip().title()
