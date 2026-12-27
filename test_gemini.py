from dotenv import load_dotenv
from google import genai

load_dotenv()

try:
    client = genai.Client()

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Hello Margaret! Introduce yourself in one friendly sentence."
    )

    print("\nSUCCESS! Gemini responded:")
    print(response.text)

except Exception as e:
    print("\nTEST FAILED")
    print("Error:", type(e).__name__)
    print("Details:", str(e))