from pathlib import Path
import os
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"
PROMPT_PATH = REPORT_DIR / "ai_analysis_prompt.md"
ENV_PATH = BASE_DIR / ".env"

REPORT_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(ENV_PATH)

RUN_API = os.getenv("RUN_OPENAI_API", "false").strip().lower() == "true"
MODEL = os.getenv("OPENAI_MODEL", "").strip()
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "2000"))


def main():
    print("\n========== OPTIONAL AI API SERVICE ==========")

    if not PROMPT_PATH.exists():
        raise FileNotFoundError(
            f"AI prompt not found: {PROMPT_PATH}. Run the pipeline through AI Input Preparation first."
        )

    prompt_text = PROMPT_PATH.read_text(encoding="utf-8").strip()
    if not prompt_text:
        raise ValueError("AI analysis prompt is empty.")

    print(f"AI prompt loaded: {len(prompt_text):,} characters")

    if not RUN_API:
        print("API CALL DISABLED")
        print("No OpenAI SDK import, API request, or API charge was made.")
        print("Use the generated ai_analysis_prompt.md in ChatGPT for manual LLM analysis.")
        return

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("RUN_OPENAI_API=true but OPENAI_API_KEY is not configured.")

    if not MODEL:
        raise ValueError("RUN_OPENAI_API=true but OPENAI_MODEL is not configured.")

    # Import only when the user explicitly enables API calls.
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "OpenAI API mode is enabled, but the openai package is not installed. "
            "Install it separately only if API use is intended."
        ) from exc

    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=MODEL,
        input=prompt_text,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )

    report_text = (response.output_text or "").strip()
    if not report_text:
        raise RuntimeError("The API returned an empty report.")

    output_path = REPORT_DIR / "llm_daily_report.md"
    output_path.write_text(report_text + "\\n", encoding="utf-8")
    print(f"LLM report saved: {output_path}")


if __name__ == "__main__":
    main()
