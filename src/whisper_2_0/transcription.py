"""
Functions for transcribing audio files.
"""

import os
import shutil
import time
from . import audio_processing
from . import api_clients
from . import config
from .spinner import Spinner


def transcribe_with_gemini(file_path):
    """Transcribe audio file using Gemini multimodal audio API."""
    if not api_clients.genai_client:
        print("Warning: GEMINI_API_KEY not found, skipping Gemini transcription")
        return None

    print(f"Transcribing audio file with Gemini: {file_path}")

    uploaded_file = None
    try:
        # Upload the audio file to Gemini
        print("Uploading audio file to Gemini...")
        uploaded_file = api_clients.genai_client.upload_file(file_path)

        # Wait for file processing to complete
        spinner = Spinner("Waiting for Gemini to process audio file")
        spinner.start()
        while uploaded_file.state.name == "PROCESSING":
            time.sleep(2)
            uploaded_file = api_clients.genai_client.get_file(uploaded_file.name)
        spinner.stop("Audio file processing complete")

        if uploaded_file.state.name == "FAILED":
            print(f"Error: Gemini file processing failed: {uploaded_file.state.name}")
            return None

        # Send to Gemini for transcription
        model = api_clients.genai_client.GenerativeModel(
            config.GEMINI_TRANSCRIPTION_MODEL
        )

        transcription_prompt = (
            "Transcribe this audio recording verbatim. "
            "Include speaker labels when you can distinguish different speakers. "
            "James O'Reilly (Senior Civil/Structural Engineer, Knight Piésold) is almost "
            "always a participant in these meetings, but he may not be the first to speak — "
            "recording often starts mid-conversation. Use context clues to identify him: "
            "he typically discusses civil/structural engineering, hydropower design, KP "
            "coordination, or AI initiatives. Label him as 'James O'Reilly:' when identified. "
            "Label other speakers by name if identifiable from context (introductions, "
            "name mentions, role references), otherwise use 'Speaker 1:', 'Speaker 2:', etc. "
            "Preserve all technical language, numbers, and proper nouns exactly as spoken. "
            "Do not summarize or paraphrase — provide the complete word-for-word transcript."
        )

        spinner = Spinner("Generating transcription with Gemini")
        spinner.start()
        response = model.generate_content([transcription_prompt, uploaded_file])
        spinner.stop("Transcription received")
        transcript = response.text.strip()

        if transcript:
            print("Gemini transcription successful.")
            return transcript
        else:
            print("Error: Gemini returned empty transcript")
            return None

    except Exception as e:
        print(f"Error during Gemini transcription: {e}")
        return None
    finally:
        # Clean up uploaded file
        if uploaded_file:
            try:
                api_clients.genai_client.delete_file(uploaded_file.name)
            except Exception:
                pass


def transcribe_chunks(chunk_files, service="openai", speaker_prompt=None):
    """Transcribe audio chunks using specified service."""
    if not chunk_files:
        return None

    transcribed_texts = []

    try:
        for i, chunk_file_path in enumerate(chunk_files):
            print(
                f"Transcribing chunk {i + 1}/{len(chunk_files)} with {service.title()}..."
            )

            with open(chunk_file_path, "rb") as audio_file_handle:
                if service == "openai":
                    openai_params = {
                        "model": "whisper-1",
                        "file": audio_file_handle,
                    }
                    if speaker_prompt:
                        openai_params["prompt"] = speaker_prompt

                    transcript = api_clients.client.audio.transcriptions.create(
                        **openai_params
                    )
                    transcribed_texts.append(transcript.text.strip())
                else:
                    print(f"Error: Unsupported transcription service: {service}")
                    return None

        return "\n\n".join(transcribed_texts)

    except Exception as e:
        print(f"Error during {service} transcription: {e}")
        return None


def transcribe_audio_file(file_path):
    """Transcribe audio file using Gemini first, then OpenAI as fallback."""
    if not file_path or not os.path.exists(file_path):
        print(f"Error: Invalid file path: {file_path}")
        return None

    print(f"Transcribing audio file: {file_path}")

    # Try Gemini first (handles large files natively, no chunking needed)
    transcript = transcribe_with_gemini(file_path)
    if transcript:
        return transcript

    print("Gemini failed, trying OpenAI...")

    try:
        chunk_files = audio_processing.create_audio_chunks(file_path)
        if not chunk_files:
            return None

        result = transcribe_chunks(
            chunk_files,
            service="openai",
            speaker_prompt=config.TRANSCRIPTION_SPEAKER_PROMPT,
        )
        return result
    finally:
        # Clean up temp chunks
        if os.path.exists(config.TEMP_CHUNK_SUBDIR):
            shutil.rmtree(config.TEMP_CHUNK_SUBDIR)
