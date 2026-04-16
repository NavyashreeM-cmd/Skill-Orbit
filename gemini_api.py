import google.generativeai as genai
import json
import re

genai.configure(api_key="AIzaSyBHHVQpeVLIg9dLel6aUlgfJ-IDRwPqqNE")

def generate_questions(topic, count=15):
    try:
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = f"""Generate {count} multiple-choice questions on the topic "{topic}". 
Each question should follow this JSON format:

[
  {{
    "question": "What is AI?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": "Option A"
  }},
  ...
]"""

        response = model.generate_content(prompt)
        content = response.text

        # Extract the JSON part only
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            questions_json = match.group(0)
            questions = json.loads(questions_json)
            return questions
        else:
            print("Failed to extract valid JSON from Gemini response.")
            return None

    except Exception as e:
        print("Gemini API Error:", e)
        return None