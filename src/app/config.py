from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    N8N_WEBHOOK_URL: str = ""
    SERPAPI_API_KEY: str = ""
    BREVO_API_KEY: str = ""
    BREVO_SENDER_EMAIL: str = ""
    
    # Razorpay Payment Gateway configuration
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
