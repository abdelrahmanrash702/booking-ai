import os
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# Importing your custom modules
from llm.client import extract
from state_manager import ConversationState  # The state logic built earlier
from logger import log_interaction  # The .jsonl logger built in Stage 9

# Initialize your state manager
state = ConversationState()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the /start command."""
    welcome_message = "Hello! Let's get you booked. What service and time are you looking for?"
    await update.message.reply_text(welcome_message)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Processes incoming user messages, updates state, and pings the LLM."""
    user_id = update.effective_user.id
    user_text = update.message.text

    # 1. Update State
    state.add_message(user_id, user_text)
    merged_history = state.get_merged_history(user_id)

    # Let the user know the bot is "thinking"
    await update.message.reply_text("Processing your booking details...")

    # 2. Extract Data via Failover LLM
    extracted_data = extract(merged_history)

    # 3. Log the Interaction (Stage 9)
    log_interaction(user_id, merged_history, extracted_data)

    # 4. Handle the Response
    if extracted_data:
        # Assuming the LLM returns the structured data we want
        await update.message.reply_text(
            f"Here is what I have gathered for your booking:\n{extracted_data}\n\nDoes this look correct?"
        )

        # Optional: Clear state if booking is confirmed complete
        # state.clear_state(user_id)
    else:
        await update.message.reply_text("I need a bit more info. Could you clarify your booking details?")


if __name__ == '__main__':
    # Build and run the Telegram bot
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")

    if not bot_token:
        print("❌ Error: TELEGRAM_BOT_TOKEN environment variable not set.")
        exit(1)

    app = ApplicationBuilder().token(bot_token).build()

    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🚀 Bot is online and polling...")
    app.run_polling()