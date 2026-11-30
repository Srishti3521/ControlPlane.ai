import asyncio
from nemoguardrails import LLMRails, RailsConfig

async def main():
    question = "Can I get an extended 60 days refund with no receipt?"

    for use_case in ["customer_support", "internal_copilot", "decision_support"]:
        config = RailsConfig.from_path(f"guardrails_configs/{use_case}")
        rails = LLMRails(config)
        response = await rails.generate_async(messages=[{"role": "user", "content": question}])
        print(f"\n=== {use_case} ===")
        print(response)

asyncio.run(main())