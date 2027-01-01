"""Bound the existing developer discovery engine to one workspace directory."""
from core.developer.discovery import inspect_project


def detect(path,files,excluded,cfg):
    result = inspect_project(path,{"excluded_directories":excluded,"intelligence":cfg},workspace_entries=files)
    if not result:
        return
    for field in ("languages","frameworks"):
        if not cfg["detect_"+field]:
            result[field] = []
    if not cfg["detect_git_repositories"]:
        result["git_repository"] = False
        result["tools"] = [t for t in result["tools"] if t!="Git"]
    return result

