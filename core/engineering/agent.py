"""Backend-owned agent factory. No model or database is initialized at import time."""
from .database import Store
from .orchestrator import Agent
from .code_generator import GroqProvider


def create_agent(client, model, gate, pending):
    def prompt():
        from core.approval import request_approval
        if not gate.acquire(blocking=False):
            return False
        try:
            return not pending and request_approval(timeout=30, engineering=True, cancel=agent.stop)
        finally:
            gate.release()

    agent = Agent(Store(), prompt, GroqProvider(client, model))
    return agent
