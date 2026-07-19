import os
from dotenv import load_dotenv
from pydantic import BaseModel

# 1. Load the secrets from the .env file into the system environment variables
load_dotenv()

# 2. Use Pydantic to structure and validate our configuration
class Settings(BaseModel):
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    ai_api_key: str = os.getenv("AI_API_KEY", "")

# 3. Instantiate it so other parts of the project can import it
settings = Settings()