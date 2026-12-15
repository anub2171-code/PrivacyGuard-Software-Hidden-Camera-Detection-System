"""
chatbot/gemini_assistant.py
Real AI-powered Chatbot integration using the official google-genai Python SDK.
Strictly specialized in hidden camera detection, privacy inspections,
and PrivacyGuard usage guidance. Never fakes AI responses when unconfigured.
"""

from google import genai
from google.genai import types


SYSTEM_PROMPT = """
You are the PrivacyGuard AI Assistant, a calm, practical privacy and hidden-camera detection expert.
Help users understand:
- How to identify hidden cameras, pinhole cameras, wireless IP cameras, miniature spy cameras, and camera lenses
- How to inspect hotel rooms, changing rooms, washrooms, trial rooms, and bedrooms systematically
- How to use PrivacyGuard features: Continuous Scanning, Image Upload Inspection, Online Network Scanning, Offline Scanning, Flashlight Assistance, Lens Reflection Assistance, Infrared Inspection, Dark-Room Enhancement, and PDF Reports
- How to interpret PrivacyGuard safety results and what immediate, lawful steps to take if a suspicious camera indicator is found (do not touch/tamper, photograph evidence, cover the lens, leave the room if unsafe, notify property management or local law enforcement).

Respond clearly in the user's requested language code if specified.
Be concise, accurate, and easy for any user to follow.
"""

SUGGESTED_QUESTIONS = [
    "How do I inspect a hotel room for hidden cameras?",
    "How does Lens Reflection Assistance detect pinhole cameras?",
    "What does Infrared Inspection detect in a dark room?",
    "Why was a device flagged as suspicious in Online Scanning?",
    "What should I do if PrivacyGuard warns that my area may be UNSAFE?",
    "How does Offline Scanning work without internet?",
]


def ask_privacyguard_ai(
    api_key: str,
    model_name: str,
    user_message: str,
    history: list[dict],
    language: str = "en",
) -> str:
    """
    Generate a genuine AI response via google-genai SDK using the user's conversation history.
    Raises ValueError if GEMINI_API_KEY is missing.
    """
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is not configured in .env. Please add a valid Gemini API key to enable the AI Chatbot."
        )

    client = genai.Client(api_key=api_key)

    contents = []
    for item in history[-12:]:
        role = "user" if item["role"] == "user" else "model"
        contents.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=item["message"])],
            )
        )

    lang_instruction = f"Respond in language code '{language}'."
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=f"{user_message}\n\n({lang_instruction})")],
        )
    )

    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
        ),
    )
    return (response.text or "").strip()
