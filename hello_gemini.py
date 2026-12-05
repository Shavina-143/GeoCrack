import os

from dotenv import load_dotenv
from google import genai

load_dotenv()              # reads GEMINI_API_KEY and GEMINI_MODEL from .env
client = genai.Client()    # picks up the key automatically

response = client.models.generate_content(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    contents="Say 'BimSanna works' in Sinhala, Tamil and English.",
)
print(response.text)