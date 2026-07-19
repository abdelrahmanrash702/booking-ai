import json
import re
import google.generativeai as genai
from schemas.booking import ExtractedRequest

# Global variable for the model index
_current_index = 0
MODELS = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3-flash"]


def init_client(api_key: str):
    """Call this from main_bot.py to configure the API."""
    genai.configure(api_key=api_key)


def get_active_model_name():
    return MODELS[_current_index]


def extract(text: str, existing_data: dict = None) -> ExtractedRequest | None:
    global _current_index
    try:
        model = genai.GenerativeModel(get_active_model_name())

        context_str = f"Current known data: {existing_data}" if existing_data else "No previous data."

        prompt = (
            f"{context_str}\n"
            f"User input: '{text}'\n"
            "Return valid JSON ONLY. Do not include any explanations, greetings, or extra text.\n"
            "Output format: {'intent': '...', 'service': '...', 'date': '...', 'time': '...', 'confidence': ..., 'missing_fields': [...]}\n"
            "CRITICAL RULES:\n"
            "1. Assume the service is 'General Appointment'. Do NOT ask the user for a service.\n"
            "2. NEVER include 'service' in the missing_fields list."
        )

        response = model.generate_content(prompt)

        # --- IMPROVED PARSER: Find the first { and last } ---
        raw_text = response.text
        match = re.search(r'\{.*\}', raw_text, re.DOTALL)

        if not match:
            print("DEBUG: Could not find JSON block in response.")
            return None

        clean_text = match.group(0)
        parsed_data = json.loads(clean_text)

        # Mapping for consistency
        intent_map = {"book_appointment": "booking", "appointment": "booking", "make_booking": "booking"}
        if parsed_data.get('intent') in intent_map:
            parsed_data['intent'] = intent_map[parsed_data['intent']]

        # Fallback for confidence
        if 'confidence' not in parsed_data:
            parsed_data['confidence'] = 1.0

        return ExtractedRequest(**parsed_data)

    except Exception as e:
        error_msg = str(e).lower()
        # Catch 429 or quota errors specifically to trigger your fallback
        if "429" in error_msg or "quota" in error_msg:
            print(f"⚠️ {get_active_model_name()} hit quota limit. Switching models...")
            _current_index = (_current_index + 1) % len(MODELS)
            # Try again with the new model
            return extract(text, existing_data)

        print(f"❌ Error during extraction: {e}")
        return None


def generate_clarification(missing_field: str) -> str:
    return f"ممكن توضح الـ {missing_field}؟"