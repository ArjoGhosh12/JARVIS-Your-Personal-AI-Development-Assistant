
import json
import re

from core.memory.database import (
    memory_db,
    utc_now,
    load_memory_settings
)

from core.memory.memory_classifier import (
    memory_classifier
)


# ==========================================================
# PREFERENCE MANAGER
# ==========================================================

class PreferenceManager:

    def __init__(self, database=None):

        self.db = (
            database
            if database is not None
            else memory_db
        )

        self.settings = load_memory_settings()

    # ------------------------------------------------------
    # NORMALIZE PREFERENCE KEY
    # ------------------------------------------------------

    @staticmethod
    def normalize_key(key):

        key = str(key).strip().casefold()

        key = re.sub(
            r"[\s-]+",
            "_",
            key
        )

        if not re.fullmatch(
            r"[a-z0-9_]{1,100}",
            key
        ):

            raise ValueError(
                "Invalid preference key."
            )

        return key

    # ------------------------------------------------------
    # CREATE OR UPDATE PREFERENCE
    # ------------------------------------------------------

    def set_preference(
        self,
        key,
        value,
        category="general"
    ):

        try:

            if not self.settings.get(
                "enabled",
                True
            ):

                return {
                    "success": False,
                    "error": "Memory is disabled."
                }

            key = self.normalize_key(key)

            category = (
                str(category).strip().casefold()
                or "general"
            )

            serialized = json.dumps(
                value,
                ensure_ascii=False,
                allow_nan=False
            )

            if len(serialized) > 4000:

                raise ValueError(
                    "Preference value is too large."
                )

            blocked_key_parts = {

                "password",
                "passwd",
                "secret",
                "token",
                "credential",
                "pin"
            }

            key_parts = set(
                key.split("_")
            )

            if (
                key_parts & blocked_key_parts
                or "api_key" in key
                or "private_key" in key
            ):

                return {
                    "success": False,
                    "blocked": True,
                    "error": (
                        "Credentials cannot be "
                        "stored as preferences."
                    )
                }

            sensitive = (
                memory_classifier
                .detect_sensitive_information(
                    f"{key}: {serialized}\n{category}"
                )
            )

            if sensitive["sensitive"]:

                return {
                    "success": False,
                    "blocked": True,
                    "error": (
                        "Sensitive preference detected."
                    )
                }

            now = utc_now()

            self.db.execute(
                """
                INSERT INTO preferences (
                    key,
                    value,
                    category,
                    created_at,
                    updated_at
                )

                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(key)

                DO UPDATE SET

                    value = excluded.value,

                    category = excluded.category,

                    updated_at = excluded.updated_at
                """,
                (
                    key,
                    serialized,
                    category,
                    now,
                    now
                )
            )

            return {
                "success": True,
                "key": key,
                "value": value,
                "category": category,
                "message": "Preference saved."
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ------------------------------------------------------
    # GET PREFERENCE
    # ------------------------------------------------------

    def get_preference(
        self,
        key,
        default=None
    ):

        key = self.normalize_key(key)

        record = self.db.fetch_one(
            """
            SELECT *
            FROM preferences
            WHERE key = ?
            """,
            (key,)
        )

        if record is None:

            return {
                "success": True,
                "found": False,
                "key": key,
                "value": default
            }

        record["value"] = json.loads(
            record["value"]
        )

        return {
            "success": True,
            "found": True,
            **record
        }

    # ------------------------------------------------------
    # LIST PREFERENCES
    # ------------------------------------------------------

    def list_preferences(
        self,
        category=None
    ):

        if category:

            rows = self.db.fetch_all(
                """
                SELECT *
                FROM preferences

                WHERE category = ?

                ORDER BY key
                """,
                (
                    str(category).strip().casefold(),
                )
            )

        else:

            rows = self.db.fetch_all(
                """
                SELECT *
                FROM preferences

                ORDER BY category, key
                """
            )

        for row in rows:

            row["value"] = json.loads(
                row["value"]
            )

        return {
            "success": True,
            "total_preferences": len(rows),
            "preferences": rows
        }

    # ------------------------------------------------------
    # DELETE PREFERENCE
    # ------------------------------------------------------

    def delete_preference(self, key):

        key = self.normalize_key(key)

        result = self.db.execute(
            """
            DELETE FROM preferences
            WHERE key = ?
            """,
            (key,)
        )

        return {
            "success": result["rowcount"] > 0,
            "deleted": result["rowcount"],
            "key": key
        }

    # ------------------------------------------------------
    # CLEAR ALL PREFERENCES
    # ------------------------------------------------------

    def clear_preferences(
        self,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": (
                    "Explicit confirmation required."
                )
            }

        result = self.db.execute(
            "DELETE FROM preferences"
        )

        self.db.checkpoint()

        return {
            "success": True,
            "deleted": result["rowcount"]
        }


preference_manager = PreferenceManager()
