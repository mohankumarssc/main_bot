import requests
import json

api_key = "AQ.Ab8RN6JBj-iArMkr5zr0v2uU9soJy71clkSolveBoR1-aDba6g"
model = "gemini-2.5-flash-lite"
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

payload = {
    "contents": [
        {
            "parts": [
                {
                    "text": "Hello! Reply with exactly 'Hello from Gemini 2.5 Flash-Lite' and nothing else."
                }
            ]
        }
    ]
}
headers = {
    "Content-Type": "application/json"
}

try:
    response = requests.post(url, json=payload, headers=headers)
    print("Status code:", response.status_code)
    if response.status_code == 200:
        print("Response JSON:")
        print(json.dumps(response.json(), indent=2))
    else:
        print("Response text:", response.text)
except Exception as e:
    print("Error:", e)
