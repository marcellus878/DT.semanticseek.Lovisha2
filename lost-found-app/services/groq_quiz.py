import os
import json
from groq import Groq

client = Groq(
    api_key=os.getenv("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")
)


def generate_quiz_groq(title, description, additional_info):

    prompt = f"""
Generate a verification quiz for a lost item.

Return ONLY JSON:

{{
  "object_type": "...",
  "questions": ["...", "..."],
  "expected_answers": ["...", "..."]
}}

Item:
Title: {title}
Description: {description}
Additional Info: {additional_info}
"""

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )

        content = response.choices[0].message.content.strip()

        start = content.find("{")
        end = content.rfind("}") + 1

        return json.loads(content[start:end])

    except Exception as e:
        print("GROQ ERROR:", e)
        return None
