
from core.developer.server_manager import server_manager


ERROR_KEYWORDS = [
    "traceback",
    "exception",
    "error",
    "failed",
    "modulenotfounderror",
    "importerror",
    "typeerror",
    "valueerror",
    "syntaxerror",
    "connectionrefused",
    "econnrefused",
    "eaddrinuse",
    "out of memory",
    "cuda error",
    "permission denied"
]


def analyze_development_errors(project, service):

    try:

        result = server_manager.read_logs(
            project,
            service,
            lines=100
        )

        if isinstance(result, dict):

            if result.get("success") is False:
                return result

            logs = result.get(
                "logs",
                result.get("output", "")
            )

        else:

            logs = str(result)

        if isinstance(logs, list):
            logs = "\n".join(map(str, logs))

        lines = str(logs).splitlines()

        errors = []

        for index, line in enumerate(lines):

            normalized = line.casefold()

            if any(
                keyword in normalized
                for keyword in ERROR_KEYWORDS
            ):

                errors.append({
                    "log_line": index + 1,
                    "message": line[:300],
                    "context": [
                        item[:250]
                        for item in lines[
                            max(0, index - 2):
                            index + 3
                        ]
                    ]
                })

        return {
            "success": True,
            "project": project,
            "service": service,
            "errors_detected": len(errors),
            "recent_errors": errors[-8:],
            "recent_logs": [
                line[:250]
                for line in lines[-10:]
            ]
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }
