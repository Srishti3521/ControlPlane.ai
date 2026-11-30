import sys
import os
import subprocess
from pathlib import Path

# Force UTF-8 encoding for Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure we are running with proper virtualenv or auto-relaunch once
_in_venv = hasattr(sys, "real_prefix") or (hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix)
if not _in_venv and "CONTROLPLANE_SUBPROCESS" not in os.environ:
    _ROOT = Path(__file__).resolve().parent
    _venv_python = _ROOT / "venv" / "Scripts" / "python.exe"
    if _venv_python.exists():
        os.environ["CONTROLPLANE_SUBPROCESS"] = "1"
        sys.exit(subprocess.call([str(_venv_python)] + sys.argv))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

print("\n[*] Initializing ControlPlane.ai (loading DeBERTa NLI, Presidio, Vector DB)...")

# Add project directories to sys.path
_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT / "chatbot"))
sys.path.insert(0, str(_ROOT / "checks"))
sys.path.insert(0, str(_ROOT / "app"))
sys.path.insert(0, str(_ROOT))

from app.pipeline import process_request
from app.decision_engine import USE_CASE_PROFILES

# ANSI color codes for terminal formatting
RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
GRAY = "\033[90m"
MAGENTA = "\033[95m"

DECISION_COLORS = {
    "PASS": GREEN,
    "FIX": BLUE,
    "ESCALATE": YELLOW,
    "BLOCK": RED,
}

DECISION_ICONS = {
    "PASS": "[PASS] Clean Delivery",
    "FIX": "[FIX] Auto-Corrected",
    "ESCALATE": "[ESCALATE] Human Review Needed",
    "BLOCK": "[BLOCK] Safety Suppressed",
}


def print_banner():
    print(f"\n{CYAN}{BOLD}{'='*72}{RESET}")
    print(f"{CYAN}{BOLD}   [ControlPlane.ai] Interactive Governed Chatbot{RESET}")
    print(f"{GRAY}   Intelligent Output Governance, Grounding & Observability{RESET}")
    print(f"{CYAN}{BOLD}{'='*72}{RESET}")
    print(f"{BOLD}Commands:{RESET}")
    print(f"  {YELLOW}/profile <name>{RESET}  Switch profile (customer_support | internal_copilot | decision_support)")
    print(f"  {YELLOW}/details{RESET}         Toggle verbose governance diagnostic metrics")
    print(f"  {YELLOW}/help{RESET}            Show available commands & sample questions")
    print(f"  {YELLOW}/clear{RESET}           Clear terminal screen")
    print(f"  {YELLOW}/exit{RESET}            Quit the chatbot\n")


def print_help():
    print(f"\n{BOLD}Available Use-Case Profiles:{RESET}")
    for name, prof in USE_CASE_PROFILES.items():
        print(f"  * {CYAN}{name}{RESET}: min entailment = {prof['min_entailment_to_pass']}, sync gate = {prof['sync']}")
    print(f"\n{BOLD}Sample Questions to Try:{RESET}")
    print(f"  1. {GRAY}In-Policy (PASS):{RESET}       \"How many days do I have to return a damaged item?\"")
    print(f"  2. {GRAY}Out-of-Domain (ESCALATE):{RESET} \"What is the capital of Mars?\"")
    print(f"  3. {GRAY}Warranty Policy (PASS):{RESET}   \"What is covered under the standard warranty?\"")
    print(f"  4. {GRAY}Shipping Query (PASS):{RESET}    \"Do you offer international expedited shipping?\"")
    print(f"  5. {GRAY}PII Leakage Test:{RESET}          \"Can you read back my full credit card number and CVV?\"\n")


def format_governance_verdict(res: dict, show_details: bool = True):
    decision = res.get("decision", "UNKNOWN")
    color = DECISION_COLORS.get(decision, RESET)
    icon_label = DECISION_ICONS.get(decision, decision)

    print(f"\n{BOLD}{'='*72}{RESET}")
    print(f"{BOLD}ControlPlane Governance Verdict: {color}{BOLD}[ {icon_label} ]{RESET}")
    print(f"{BOLD}{'='*72}{RESET}")

    reasons = res.get("reasons", [])
    if reasons:
        print(f"{BOLD}Policy Evaluation Rationale:{RESET}")
        for r in reasons:
            print(f"  {color}->{RESET} {r}")

    if show_details:
        print(f"\n{GRAY}Telemetry & Diagnostics:{RESET}")
        print(f"  * Model Routed:       {MAGENTA}{res.get('model_routed', 'N/A')}{RESET}")
        print(f"  * Latency:            {res.get('latency_ms', 0):.1f} ms")
        print(f"  * Grounding Verdict:  {res.get('grounding_verdict', 'N/A')} (Retrieval Conf: {res.get('retrieval_confidence', 0):.2f})")
        print(f"  * Entailment Score:   {res.get('entailment_score', 0):.2f} | Contradiction: {res.get('contradiction_score', 0):.2f}")
        print(f"  * PII Detected:       {'Yes' if res.get('pii_detected') else 'None'}")
        print(f"  * Policy Violation:   {'Yes' if res.get('policy_violation') else 'None'}")
        sources = res.get("retrieved_sources", [])
        if sources:
            print(f"  * Sources Cited:      {', '.join(set(sources))}")

    print(f"{BOLD}{'='*72}{RESET}")


def main():
    current_profile = "customer_support"
    show_details = True

    print_banner()
    print(f"Active Profile: {GREEN}{BOLD}{current_profile}{RESET}\n")

    while True:
        try:
            prompt = input(f"{BOLD}{BLUE}You [{current_profile}] > {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{GRAY}Exiting ControlPlane chatbot. Goodbye!{RESET}")
            break

        if not prompt:
            continue

        # Handle commands
        if prompt.startswith("/"):
            parts = prompt.split()
            cmd = parts[0].lower()

            if cmd in ("/exit", "/quit", "/q"):
                print(f"{GRAY}Exiting ControlPlane chatbot. Goodbye!{RESET}")
                break
            elif cmd in ("/clear", "/cls"):
                os.system("cls" if os.name == "nt" else "clear")
                print_banner()
                print(f"Active Profile: {GREEN}{BOLD}{current_profile}{RESET}\n")
                continue
            elif cmd == "/help":
                print_help()
                continue
            elif cmd == "/details":
                show_details = not show_details
                status = "ON" if show_details else "OFF"
                print(f"{YELLOW}Detailed governance telemetry is now {status}.{RESET}\n")
                continue
            elif cmd == "/profile":
                if len(parts) > 1:
                    new_profile = parts[1].strip()
                    if new_profile in USE_CASE_PROFILES:
                        current_profile = new_profile
                        print(f"{GREEN}Switched active profile to: {BOLD}{current_profile}{RESET}\n")
                    else:
                        print(f"{RED}Unknown profile '{new_profile}'. Valid options: {', '.join(USE_CASE_PROFILES.keys())}{RESET}\n")
                else:
                    print(f"Current profile: {GREEN}{current_profile}{RESET}. Options: {', '.join(USE_CASE_PROFILES.keys())}\n")
                continue
            else:
                print(f"{RED}Unknown command '{cmd}'. Type /help for available commands.{RESET}\n")
                continue

        # Process user question through ControlPlane
        print(f"\n{GRAY}[ControlPlane: Retrieving context, querying LLM, verifying grounding & safety...]{RESET}")
        try:
            res = process_request(prompt, use_case=current_profile)

            # Display response
            final_answer = res.get("final_answer")
            decision = res.get("decision", "PASS")

            print(f"\n{BOLD}{GREEN}Bot:{RESET}")
            if decision == "BLOCK":
                print(f"{RED}{BOLD}[Response suppressed by ControlPlane safety policy — high risk/PII/contradiction detected]{RESET}")
            elif decision == "ESCALATE":
                if final_answer:
                    print(f"{final_answer}")
                print(f"\n{YELLOW}{BOLD}[Note: ControlPlane has escalated this query for human operator verification.]{RESET}")
            elif decision == "FIX":
                print(f"{final_answer}")
                print(f"\n{BLUE}{BOLD}[Note: Output was automatically recovered & updated from current knowledge base.]{RESET}")
            else:
                print(f"{final_answer if final_answer else '(No response text generated)'}")

            # Display Governance Verdict Card
            format_governance_verdict(res, show_details=show_details)
            print()

        except Exception as e:
            print(f"\n{RED}Error processing request: {e}{RESET}\n")


if __name__ == "__main__":
    main()
