from schemas.state import user_sessions, ConversationState
from llm.client import extract, generate_clarification


def chat_loop():
    print("Bot: Hello! I'm ready to book. (Type 'quit' to exit)")
    chat_id = "user_123"

    # Initialize state
    user_sessions[chat_id] = ConversationState(chat_id=chat_id)
    state = user_sessions[chat_id]

    while True:
        text = input("You: ")
        if text.lower() == "quit": break

        request = extract(text)

        if request.missing_fields:
            missing = request.missing_fields[0]
            question = generate_clarification(missing)
            state.last_bot_message = question
            print(f"Bot: {question}")
        else:
            print(f"Bot: Perfect! Booking confirmed for {request.date} at {request.time}.")
            state.current_request = None


if __name__ == "__main__":
    chat_loop()