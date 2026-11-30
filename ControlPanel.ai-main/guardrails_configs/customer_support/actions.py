import sys, os

# Makes the project root importable so `from app.pipeline import ...`
# resolves regardless of where NeMo invokes this action from.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from nemoguardrails.actions import action
from app.pipeline import process_request

USE_CASE = "customer_support"


@action(name="run_controlplane")
async def run_controlplane(question: str) -> dict:
    return process_request(question, use_case=USE_CASE)
