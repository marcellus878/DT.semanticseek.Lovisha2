import os
import json
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def generate_quiz_llm(title, description, additional_info):

    prompt = f"""
You are an AI system for a lost-and-found application.

Your job:
1. Understand the object
2. Extract attributes dynamically
3. Extract location details (if any)
4. Generate verification questions

IMPORTANT:
- Input can be messy or unstructured
- DO NOT assume format
- Extract what is available

OUTPUT STRICT JSON ONLY:

{{
  "object_type": "...",

  "attributes": {{
    "color": "...",
    "contents": "...",
    "other": "..."
  }},

  "location": {{
    "block": "...",
    "floor": "...",
    "room": "...",
    "area": "..."
  }},

  "questions": ["..."],
  "expected_answers": ["..."]
}}

INPUT:
Title: {title}
Description: {description}
Additional Info: {additional_info}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You extract structured data and generate quiz.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )

    content = response.choices[0].message.content.strip()

    try:
        return json.loads(content)
    except:
        print("LLM RAW OUTPUT:", content)
        return None
