"""Configuration for Termagent"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base directory for termagent
TERMAGENT_DIR = Path.home() / ".termagent"
TERMAGENT_DIR.mkdir(exist_ok=True)

# Subdirectories
CODE_DIR = TERMAGENT_DIR / "code"
CODE_DIR.mkdir(exist_ok=True)

TEMP_DIR = TERMAGENT_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

PRINCIPLES_FILE = TERMAGENT_DIR / "principles"
CONTEXT_FILE = TERMAGENT_DIR / "context.json"

# Context management
MAX_CONTEXT_TOKENS = 8000  # Maximum tokens before summarization
SUMMARY_THRESHOLD = 0.9  # Summarize when 90% full

# Default API settings
DEFAULT_TEMPERATURE = float(os.getenv("DEFAULT_TEMPERATURE", "0.7"))

# Cloudsway API settings (OpenAI-compatible)
# Note: base_url should be like: https://genaiapi.cloudsway.net/v1/ai/{your_endpoint_id}
# OpenAI client will automatically append /chat/completions
# IMPORTANT: Do not hardcode API keys or endpoint IDs in this file!
# Set them in .env file or environment variables.
CLOUDSWAY_API_KEY = os.getenv("CLOUDSWAY_API_KEY")
CLOUDSWAY_BASE_URL = os.getenv("CLOUDSWAY_BASE_URL")  # Must be set in .env
CLOUDSWAY_MODEL = os.getenv("CLOUDSWAY_MODEL", "MaaS_Sonnet_4")

