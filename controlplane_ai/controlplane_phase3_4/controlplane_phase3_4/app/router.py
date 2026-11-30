def route_query(question: str, use_case: str) -> str:
    if use_case == "decision_support":
        return "gemini-1.5-pro"
    complex_signals = ["why", "compare", "explain", "exception"]
    is_complex = len(question.split()) > 20 or any(s in question.lower() for s in complex_signals)
    return "gemini-1.5-pro" if is_complex else "gemini-1.5-flash"