
import json
from pathlib import Path


def detect_frameworks(project_path):

    root = Path(project_path)
    frameworks = set()

    package_file = root / "package.json"

    if package_file.is_file():

        try:
            package = json.loads(
                package_file.read_text(encoding="utf-8")
            )

            dependencies = {
                **package.get("dependencies", {}),
                **package.get("devDependencies", {})
            }

            mapping = {
                "next": "Next.js",
                "react": "React",
                "vite": "Vite",
                "express": "Express.js",
                "@nestjs/core": "NestJS",
                "vue": "Vue.js",
                "@angular/core": "Angular",
                "typescript": "TypeScript"
            }

            frameworks.add("Node.js")

            for dependency, framework in mapping.items():
                if dependency in dependencies:
                    frameworks.add(framework)

        except (OSError, ValueError):
            pass

    python_files = [
        root / "requirements.txt",
        root / "pyproject.toml",
        root / "environment.yml",
        root / "Pipfile"
    ]

    python_dependencies = ""

    for file in python_files:

        if file.is_file():

            frameworks.add("Python")

            python_dependencies += file.read_text(
                encoding="utf-8",
                errors="ignore"
            ).lower()

    python_mapping = {
        "fastapi": "FastAPI",
        "flask": "Flask",
        "django": "Django",
        "streamlit": "Streamlit",
        "torch": "PyTorch",
        "tensorflow": "TensorFlow",
        "ultralytics": "YOLO",
        "opencv": "OpenCV",
        "scikit-learn": "Scikit-learn",
        "langchain": "LangChain",
        "chromadb": "ChromaDB",
        "xgboost": "XGBoost",
        "geopandas": "GeoPandas",
        "rasterio": "Rasterio",
        "openwakeword": "OpenWakeWord"
    }

    for dependency, framework in python_mapping.items():

        if dependency in python_dependencies:
            frameworks.add(framework)

    if any(root.glob("*.py")):
        frameworks.add("Python")

    if any(root.glob("*.ipynb")):
        frameworks.add("Jupyter")

    if any(root.glob("*.cu")):
        frameworks.add("CUDA")

    if any(root.glob("*.cpp")):
        frameworks.add("C++")

    if (root / "pom.xml").exists():
        frameworks.add("Java/Maven")

    if (root / "manage.py").exists():
        frameworks.add("Django")

    if (root / "Dockerfile").exists():
        frameworks.add("Docker")

    compose_files = [
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml"
    ]

    if any((root / name).exists() for name in compose_files):
        frameworks.add("Docker Compose")

    if (root / ".git").exists():
        frameworks.add("Git")

    return sorted(frameworks)
