from schemas.config import settings
from llm.client import extract, generate_clarification, init_client
from schemas.state import user_sessions, ConversationState

# Initialize the API key
init_client(settings.ai_api_key)


def chat_loop():
    print("--- Bot Initialized (Type 'quit' to exit) ---")
    chat_id = "user_123"

    # Initialize state
    user_sessions[chat_id] = ConversationState(chat_id=chat_id)
    state = user_sessions[chat_id]

    while True:
        # 1. Get input FIRST
        text = input("\nYou: ")

        if text.lower() == "quit":
            print("Goodbye!")
            break

        # 2. Get existing data AFTER we have a session
        existing_data = state.current_request.model_dump() if state.current_request else None

        # 3. Process extraction using both input and existing context
        new_data = extract(text, existing_data=existing_data)

        if not new_data:
            print("Bot: Sorry, I couldn't process that. Please try again.")
            continue

        # 4. Merge logic (Correctly aligned now!)
        if state.current_request:
            for field, value in new_data.model_dump().items():
                # Check for 'is not None' so empty lists [] can overwrite old data!
                if value is not None:
                    setattr(state.current_request, field, value)
        else:
            state.current_request = new_data

        # 5. Check for missing fields
        if state.current_request.missing_fields:
            missing = state.current_request.missing_fields[0]
            question = generate_clarification(missing)
            print(f"Bot: {question}")
        else:
            print(f"Bot: Perfect! Booking confirmed for {state.current_request.date} at {state.current_request.time} for {state.current_request.service}.")
            state.current_request = None


if __name__ == "__main__":
    chat_loop()