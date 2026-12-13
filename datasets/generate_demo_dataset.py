"""
Generates a clearly labelled SYNTHETIC demonstration dataset for the 10 job categories
and labelled resume-JD relevance pairs for semantic matching evaluation.

NOTE: This is synthetic demonstration data for pipeline verification and academic demo.
For production accuracy, place a permitted public resume CSV/JSON in datasets/raw/.
"""
import csv
import random
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent / "raw"

CATEGORY_TEMPLATES = {
    "Software Engineer": {
        "skills": ["C++", "Java", "Python", "Data Structures", "Algorithms", "System Design", "Git", "SQL", "Unit Testing", "OOP", "Linux", "Agile"],
        "projects": [
            "Distributed task scheduler with fault-tolerant worker queues",
            "Compiler front-end parser and AST optimizer in C++",
            "High-throughput caching service with LRU eviction and metrics",
            "Automated CI/CD test runner and code coverage reporter",
        ],
        "titles": ["Software Engineer", "Associate Software Engineer", "SDE Intern", "Junior Systems Developer"],
    },
    "Data Scientist": {
        "skills": ["Python", "R", "Pandas", "NumPy", "Scikit-learn", "Statistics", "Hypothesis Testing", "SQL", "Jupyter", "Matplotlib", "Seaborn", "A/B Testing"],
        "projects": [
            "Customer churn prediction model using gradient boosting and SHAP",
            "Time-series demand forecasting pipeline for retail inventory",
            "Exploratory statistical analysis of healthcare readmission trends",
            "Credit risk scoring study with ROC-AUC and calibration curves",
        ],
        "titles": ["Data Scientist", "Junior Data Scientist", "Data Science Intern", "Quantitative Analyst"],
    },
    "Web Developer": {
        "skills": ["HTML5", "CSS3", "JavaScript", "React", "Node.js", "Express", "Tailwind CSS", "REST APIs", "MongoDB", "SQL", "Responsive Design", "Git"],
        "projects": [
            "Full-stack event booking web application with responsive UI",
            "E-commerce storefront with cart state, search filters, and checkout",
            "Real-time collaborative notes app using WebSockets and React",
            "College placement portal with role-based authentication",
        ],
        "titles": ["Web Developer", "Full Stack Web Developer", "Web Engineering Intern", "Junior Web Developer"],
    },
    "Backend Developer": {
        "skills": ["FastAPI", "Django", "Node.js", "PostgreSQL", "MySQL", "Redis", "REST APIs", "GraphQL", "Docker", "Microservices", "JWT", "SQLAlchemy"],
        "projects": [
            "Multi-tenant billing microservice with idempotent webhook handling",
            "Rate-limited API gateway and Redis-backed session store",
            "Asynchronous PDF processing queue with PostgreSQL persistence",
            "Role-based access control service with JWT and audit logging",
        ],
        "titles": ["Backend Developer", "API Engineer", "Backend Engineering Intern", "Server-Side Developer"],
    },
    "Frontend Developer": {
        "skills": ["React", "TypeScript", "JavaScript", "Next.js", "Tailwind CSS", "Redux", "HTML5", "CSS3", "Vite", "Accessibility", "Jest", "Figma"],
        "projects": [
            "Interactive SaaS analytics dashboard with Recharts and dark theme",
            "Accessible component library with keyboard navigation and unit tests",
            "Design-system implementation in React, TypeScript, and Tailwind CSS",
            "Progressive web app with offline caching and lazy code splitting",
        ],
        "titles": ["Frontend Developer", "UI Engineer", "React Developer", "Frontend Intern"],
    },
    "Java Developer": {
        "skills": ["Java", "Spring Boot", "Spring MVC", "Hibernate", "JPA", "Maven", "Gradle", "JUnit", "MySQL", "REST APIs", "Microservices", "Kafka"],
        "projects": [
            "Enterprise inventory management system using Spring Boot and JPA",
            "Banking ledger REST service with JUnit integration tests",
            "Order processing microservices with Spring Cloud and Kafka",
            "Library automation backend in Java 17, Hibernate, and MySQL",
        ],
        "titles": ["Java Developer", "Java Backend Engineer", "Spring Boot Developer", "Java Intern"],
    },
    "Python Developer": {
        "skills": ["Python", "FastAPI", "Django", "Flask", "Pytest", "SQLAlchemy", "PostgreSQL", "Celery", "Pandas", "REST APIs", "Git", "Docker"],
        "projects": [
            "Automated resume parsing API built with FastAPI and PyMuPDF",
            "Django e-learning platform with automated Pytest test suite",
            "Asynchronous ETL pipeline in Python with Celery and PostgreSQL",
            "CLI log analyzer and anomaly reporter packaged with Poetry",
        ],
        "titles": ["Python Developer", "Python Backend Engineer", "Python Intern", "Automation Developer"],
    },
    "DevOps Engineer": {
        "skills": ["Docker", "Kubernetes", "Terraform", "AWS", "CI/CD", "GitHub Actions", "Jenkins", "Linux", "Bash", "Prometheus", "Grafana", "Ansible"],
        "projects": [
            "Zero-downtime Kubernetes deployment pipeline with GitHub Actions",
            "Infrastructure-as-Code AWS VPC and ECS cluster using Terraform",
            "Centralized observability stack with Prometheus, Grafana, and Loki",
            "Automated Docker image security scanning and Helm chart releases",
        ],
        "titles": ["DevOps Engineer", "Site Reliability Intern", "Cloud Infrastructure Engineer", "Build & Release Engineer"],
    },
    "Cybersecurity Analyst": {
        "skills": ["Network Security", "SIEM", "Splunk", "Wireshark", "Nmap", "OWASP Top 10", "Burp Suite", "Penetration Testing", "Incident Response", "Linux", "Firewalls", "IAM"],
        "projects": [
            "Web application vulnerability assessment following OWASP Top 10",
            "SIEM log correlation rules for brute-force and lateral movement detection",
            "Packet capture analysis lab using Wireshark and Snort IDS",
            "Automated port-scanning and TLS configuration audit script",
        ],
        "titles": ["Cybersecurity Analyst", "SOC Analyst", "Security Intern", "Information Security Analyst"],
    },
    "Machine Learning Engineer": {
        "skills": ["PyTorch", "TensorFlow", "Scikit-learn", "Transformers", "NLP", "Computer Vision", "MLflow", "ONNX", "FastAPI", "Docker", "Python", "Feature Engineering"],
        "projects": [
            "Sentence-transformer semantic search engine served via FastAPI",
            "Plant disease image classification model exported to ONNX Runtime",
            "End-to-end MLOps training and model registry pipeline with MLflow",
            "Named entity recognition fine-tuning pipeline using HuggingFace",
        ],
        "titles": ["Machine Learning Engineer", "AI/ML Intern", "Applied ML Engineer", "NLP Engineer"],
    },
}

DEGREES = [
    "B.E. in Computer Science & Engineering",
    "B.Tech in Information Technology",
    "B.Sc in Computer Science",
    "M.Tech in Software Systems",
]


def generate_synthetic_datasets(samples_per_class: int = 30, seed: int = 42) -> tuple[Path, Path]:
    rng = random.Random(seed)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    resumes_path = RAW_DIR / "synthetic_resumes_demo.csv"
    rows = []
    for category, cfg in CATEGORY_TEMPLATES.items():
        for idx in range(samples_per_class):
            chosen_skills = rng.sample(cfg["skills"], k=rng.randint(6, len(cfg["skills"])))
            chosen_projects = rng.sample(cfg["projects"], k=2)
            title = rng.choice(cfg["titles"])
            degree = rng.choice(DEGREES)
            years = rng.choice(["0-1 years", "1-2 years", "2-3 years", "Fresher"])
            text = (
                f"Target Role: {title}. Experience: {years}. "
                f"Education: {degree}. "
                f"Technical Skills: {', '.join(chosen_skills)}. "
                f"Projects: 1) {chosen_projects[0]} using {chosen_skills[0]} and {chosen_skills[1]}. "
                f"2) {chosen_projects[1]} utilizing {chosen_skills[2]} and {chosen_skills[3]}. "
                f"Summary: Motivated {title} focused on building reliable solutions in {category}."
            )
            rows.append({
                "resume_text": text,
                "category": category,
                "dataset_source": "synthetic_demo",
            })

    rng.shuffle(rows)
    with open(resumes_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["resume_text", "category", "dataset_source"])
        writer.writeheader()
        writer.writerows(rows)

    # Generate labelled resume-JD relevance pairs (1 = relevant, 0 = non-relevant)
    pairs_path = RAW_DIR / "jd_matching_pairs_demo.csv"
    pair_rows = []
    categories = list(CATEGORY_TEMPLATES.keys())
    for cat in categories:
        cfg = CATEGORY_TEMPLATES[cat]
        jd_text = (
            f"We are hiring a {cat}. Required skills: {', '.join(cfg['skills'][:6])}. "
            f"Responsibilities include {cfg['projects'][0].lower()}."
        )
        pos_resume = (
            f"Experienced {cat} with strong background in {', '.join(cfg['skills'][:7])}. "
            f"Built {cfg['projects'][0]} and {cfg['projects'][1]}."
        )
        neg_cat = rng.choice([c for c in categories if c != cat])
        neg_cfg = CATEGORY_TEMPLATES[neg_cat]
        neg_resume = (
            f"Candidate specializing in {neg_cat} with skills in {', '.join(neg_cfg['skills'][:6])}. "
            f"Built {neg_cfg['projects'][0]}."
        )
        pair_rows.append({"job_description": jd_text, "resume_text": pos_resume, "label": 1, "category": cat})
        pair_rows.append({"job_description": jd_text, "resume_text": neg_resume, "label": 0, "category": cat})

    with open(pairs_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["job_description", "resume_text", "label", "category"])
        writer.writeheader()
        writer.writerows(pair_rows)

    return resumes_path, pairs_path


if __name__ == "__main__":
    r_path, p_path = generate_synthetic_datasets()
    print(f"Generated synthetic demonstration resumes at: {r_path}")
    print(f"Generated synthetic JD matching pairs at: {p_path}")
