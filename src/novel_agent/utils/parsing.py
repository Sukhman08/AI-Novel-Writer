import json
import re
from typing import Any, Dict

def extract_json(text: str) -> Dict[str, Any]:
    """
    Extracts JSON from a string, handling Markdown code blocks.
    """
    # Try to find JSON within code blocks
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        json_str = match.group(1)
    else:
        # Try to find the first '{' and last '}'
        start = text.find('{')
        end = text.rfind('}')
        if start != -1 and end != -1:
            json_str = text[start:end+1]
        else:
            json_str = text

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Fallback: aggressive cleanup if needed, but for now return raw or error
        # In a real system, we might use an LLM to repair the JSON
        raise ValueError(f"Could not parse JSON from text: {text[:100]}...")
