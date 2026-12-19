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
    # The assistant stops calling the model after this many calls in a day
    max_model_calls_per_day: int = 200


# Real addresses that may receive LIVE_TEST email, separated by commas (set in .env only)
    live_recipient_allowlist: str = ""
    # Most times one send is tried before giving up
    max_send_attempts: int = 3
    # Sending stops when the recorded cost of attempts reaches this
    max_demo_spend_inr: float = 500

    # Gmail account that sends the live test emails, and its app password (not the normal password)
    gmail_address: str = ""
    gmail_app_password: str = ""
    # Public address of the recipient link server, for example the tunnel URL
    public_base_url: str = ""
    # Confirm, click and checkout links stop working after this many hours
    link_expire_hours: float = 72


# Load the settings once; other files import this object
settings = Settings()
