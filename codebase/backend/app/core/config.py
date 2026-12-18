# Path handles file locations
from pathlib import Path

# Pydantic reads settings from the environment and .env, and checks their types
from pydantic_settings import BaseSettings, SettingsConfigDict

# Go up from this file to the codebase folder, then pick its .env file
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"  # codebase/.env


# Every setting the backend uses, in one place
class Settings(BaseSettings):
    # Read ENV_FILE and ignore entries not listed here; Windows environment variables win over the file
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    # Database address, user and password (required)
    database_url: str
    # Secret used to sign login tokens (required)
    jwt_secret: str  # no default: the app must not start with a guessable secret
    # Signing method for tokens
    jwt_algorithm: str = "HS256"
    # A login token stops working after this many minutes
    jwt_expire_minutes: int = 60

    # Passwords for the four demo users (set in .env; used only by create_demo_users)
    demo_viewer_password: str = ""
    demo_analyst_password: str = ""
    demo_manager_password: str = ""
    demo_approver_password: str = ""

    # OpenAI key; empty means AI calls are not available
    openai_api_key: str = ""
    # OpenAI model to call
    openai_model: str = "gpt-4o-mini"


# Load the settings once; other files import this object
settings = Settings()
