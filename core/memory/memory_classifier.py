
import re


# ==========================================================
# MEMORY CLASSIFIER
# ==========================================================

class MemoryClassifier:

    MEMORY_TYPES = {
        "semantic",
        "episodic",
        "preference",
        "procedural",
        "project"
    }

    SENSITIVE_PATTERNS = {

        "password": (
            r"\b(?:password|passwd|passphrase|pin)"
            r"\s*(?:is|=|:)\s*\S+"
        ),

        "api_key": (
            r"\b(?:api[\s_-]?key|access[\s_-]?token|"
            r"secret[\s_-]?key)"
            r"\s*(?:is|=|:)\s*\S+"
        ),

        "private_key": (
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
        ),

        "github_token": (
            r"\b(?:ghp_|gho_|github_pat_)[A-Za-z0-9_]+"
        ),

        "groq_key": (
            r"\bgsk_[A-Za-z0-9_-]+"
        ),

        "bearer_token": (
            r"\bBearer\s+[A-Za-z0-9._-]+"
        ),

        "aws_access_key": (
            r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
        ),

        "payment_card_candidate": (
            r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"
        )
    }

    PREFERENCE_PATTERNS = [

        r"\bi prefer\b",
        r"\bi like\b",
        r"\bi dislike\b",
        r"\bmy favorite\b",
        r"\bmy favourite\b",
        r"\bmy preferred\b",
        r"\bi usually use\b",
        r"\bi always use\b"
    ]

    PROCEDURAL_PATTERNS = [

        r"\bworkflow\b",
        r"\bprocedure\b",
        r"\bstep by step\b",
        r"\bhow to\b",
        r"\bwhenever\b",
        r"\bfirst\b.*\bthen\b",
        r"\bdeployment process\b"
    ]

    EPISODIC_PATTERNS = [

        r"\byesterday\b",
        r"\blast week\b",
        r"\blast month\b",
        r"\btoday we\b",
        r"\bwe discussed\b",
        r"\bi completed\b",
        r"\bi attended\b",
        r"\bi visited\b"
    ]

    # ------------------------------------------------------
    # SENSITIVE INFORMATION DETECTION
    # ------------------------------------------------------

    def detect_sensitive_information(self, content):

        matches = []

        for category, pattern in (
            self.SENSITIVE_PATTERNS.items()
        ):

            if re.search(
                pattern,
                content,
                flags=re.IGNORECASE
            ):

                matches.append(category)

        return {
            "sensitive": bool(matches),
            "categories": matches
        }

    # ------------------------------------------------------
    # CLASSIFY MEMORY
    # ------------------------------------------------------

    def classify(self, content, project=None):

        text = content.casefold()

        for pattern in self.PREFERENCE_PATTERNS:

            if re.search(pattern, text):

                return "preference"

        for pattern in self.PROCEDURAL_PATTERNS:

            if re.search(pattern, text):

                return "procedural"

        for pattern in self.EPISODIC_PATTERNS:

            if re.search(pattern, text):

                return "episodic"

        if project:

            return "project"

        return "semantic"

    # ------------------------------------------------------
    # ESTIMATE IMPORTANCE
    # ------------------------------------------------------

    def estimate_importance(
        self,
        content,
        memory_type
    ):

        defaults = {
            "semantic": 0.60,
            "episodic": 0.50,
            "preference": 0.75,
            "procedural": 0.80,
            "project": 0.80
        }

        score = defaults.get(
            memory_type,
            0.50
        )

        text = content.casefold()

        important_words = [

            "important",
            "primary",
            "critical",
            "always",
            "never",
            "essential",
            "priority"
        ]

        for word in important_words:

            if re.search(
                rf"\b{word}\b",
                text
            ):

                score += 0.05

        return round(
            min(score, 1.0),
            2
        )

    # ------------------------------------------------------
    # GENERATE BASIC TAGS
    # ------------------------------------------------------

    def generate_tags(
        self,
        content,
        memory_type,
        project=None
    ):

        tags = {memory_type}

        if project:

            tags.add(project.casefold())

        technology_keywords = [

            "python",
            "javascript",
            "typescript",
            "react",
            "next.js",
            "fastapi",
            "docker",
            "github",
            "git",
            "cuda",
            "pytorch",
            "tensorflow",
            "machine learning",
            "deep learning",
            "mongodb",
            "postgresql",
            "sqlite",
            "vs code",
            "windows",
            "linux"
        ]

        text = content.casefold()

        for keyword in technology_keywords:

            if re.search(
                rf"(?<!\w){re.escape(keyword)}(?!\w)",
                text
            ):

                tags.add(keyword)

        return sorted(tags)

    # ------------------------------------------------------
    # COMPLETE MEMORY ANALYSIS
    # ------------------------------------------------------

    def analyze(
        self,
        content,
        project=None
    ):

        sensitive = (
            self.detect_sensitive_information(
                content
            )
        )

        memory_type = self.classify(
            content,
            project
        )

        importance = self.estimate_importance(
            content,
            memory_type
        )

        tags = self.generate_tags(
            content,
            memory_type,
            project
        )

        return {
            "memory_type": memory_type,
            "importance": importance,
            "tags": tags,
            "sensitive": sensitive["sensitive"],
            "sensitive_categories": (
                sensitive["categories"]
            )
        }


memory_classifier = MemoryClassifier()
