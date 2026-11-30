import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from nemoguardrails.actions import action
from app.pipeline import process_request

@action(name="run_controlplane")
async def run_controlplane(question: str) -> dict:
    return process_request(question, use_case="internal_copilot")