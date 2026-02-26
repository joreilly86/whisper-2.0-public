"""
Configuration constants for the Voice Note Processor.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(override=True)

# Audio Processing
MAX_CHUNK_SIZE_BYTES = 24.5 * 1024 * 1024  # 24.5 MB
TARGET_BITRATE_KBPS = "192k"
TEMP_CHUNK_SUBDIR = "temp_voice_chunks"
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac", ".ogg")

# File Paths
POST_PROCESSING_PROMPT_FILE = "post_processing_prompt.txt"
BACKUP_FOLDER = "transcription_backups"
QUEUE_FILE = "processing_queue.txt"
PROCESSED_FILES_LOG = "processed_files.txt"
TEMP_DOWNLOAD_DIR = "temp_downloads"
TRANSCRIPTION_SPEAKER_PROMPT = os.getenv(
    "TRANSCRIPTION_SPEAKER_PROMPT",
    "Please clearly distinguish speaker turns in the transcript. "
    "Use labels like 'Speaker 1:' and 'Speaker 2:' when not provided and "
    "preserve all technical language and punctuation.",
)

# Notion Configuration
NOTION_MAX_CHUNK_SIZE = 2000  # Characters per block
NOTION_TIMEOUT = 10  # Seconds

# File Detection
TEMP_FILE_PATTERNS = [
    "temp",
    "tmp",
    "recording",
    "rec_",
    ".part",
    ".tmp",
    "~",
    "untitled",
    "new recording",
    "voice memo",
]
TEMP_FILE_AGE_THRESHOLD = 30  # Seconds

# Notification Settings
NOTIFICATION_TIMEOUT_SUCCESS = 15  # Seconds
NOTIFICATION_TIMEOUT_ERROR = 20  # Seconds
NOTIFICATION_TIMEOUT_BATCH = 10  # Seconds

# API Keys
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
NOTION_API_KEY = os.getenv("NOTION_API_KEY")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID")
GEMINI_SUMMARIZATION_MODEL = os.getenv(
    "GEMINI_SUMMARIZATION_MODEL", "gemini-3-pro-preview"
)
GEMINI_TRANSCRIPTION_MODEL = os.getenv(
    "GEMINI_TRANSCRIPTION_MODEL", "gemini-3.1-pro-preview"
)
OPENAI_SUMMARIZATION_MODEL = os.getenv("OPENAI_SUMMARIZATION_MODEL", "gpt-5")

# Configuration validation
def validate_configuration():
    """Validate that required configuration is present."""
    errors = []

    # Check if .env file exists
    if not os.path.exists('.env'):
        errors.append("Error: .env file not found. Please copy .env.example to .env and configure your API keys.")
        return errors

    # Gemini is required for both transcription and summarization
    if not GEMINI_API_KEY:
        errors.append("Error: GEMINI_API_KEY not found. Gemini is required for transcription and summarization. Please set GEMINI_API_KEY in .env file")

    # OpenAI is optional fallback
    if not OPENAI_API_KEY:
        print("Warning: OPENAI_API_KEY not found. OpenAI fallback for transcription/summarization will be unavailable.")

    # Check Notion configuration
    if not NOTION_API_KEY:
        errors.append("Error: NOTION_API_KEY not found in .env file")

    if not NOTION_DATABASE_ID:
        errors.append("Error: NOTION_DATABASE_ID not found in .env file")

    return errors
