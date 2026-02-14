from __future__ import annotations

import json
import logging
from typing import List, Optional
import httpx
from .models import LLMEntity, AnonymizationConfig

logger = logging.getLogger(__name__)

def _build_system_prompt(config: Optional[AnonymizationConfig] = None) -> str:
    base_prompt = (
        "You are a PII (Personally Identifiable Information) extractor for Italian text. "
        "Your task is to identify and extract ALL sensitive information from the input text.\n\n"
        "CRITICAL: You MUST return a JSON object with an \"entities\" array containing ALL matches found.\n"
        "Output format (JSON only, no markdown, no code blocks, no explanations):\n"
        "{\"entities\":[{\"start\":0,\"end\":1,\"entity_type\":\"PERSON\",\"text\":\"...\",\"confidence\":0.9}]}\n\n"
        "Rules:\n"
        "- start/end are 0-based character offsets into the ORIGINAL input text.\n"
        "- end is exclusive (the character at end is NOT included).\n"
        "- To find offsets: count characters from the start of the input text (including spaces, newlines, punctuation).\n"
        "- The 'text' field MUST contain the exact substring found in the input.\n"
        "- To compute offsets: search for the entity text in the input, or count characters manually.\n"
        "- Example: if input is 'Hello Mario' and you find 'Mario', search for 'Mario' - it starts at position 6 (after 'Hello ').\n"
        "- Approximate offsets are acceptable - the system can validate them.\n"
        "- Do not overlap entities; prefer longer/specific spans.\n"
        "- CRITICAL: You MUST return entities even if offsets are approximate - DO NOT return empty array!\n"
        "- You MUST extract ALL instances of the following entity types found in the text:\n"
    )
    
    if config and config.entities:
        # Add entity types with descriptions
        for entity in config.entities:
            examples_str = ", ".join(entity.examples)
            base_prompt += f"  * {entity.type}: {entity.description} (examples: {examples_str})\n"
        entity_types = ", ".join([e.type for e in config.entities])
        base_prompt += f"- Use entity_type from: {entity_types}, OTHER_ID\n"
    else:
        base_prompt += (
            "  * PERSON: Full names of people\n"
            "  * EMAIL: Email addresses\n"
            "  * PHONE: Phone numbers\n"
            "  * ADDRESS: Physical addresses\n"
            "  * IT_FISCAL_CODE: Italian fiscal code (16 alphanumeric)\n"
            "  * CREDIT_CARD: Credit card numbers\n"
            "  * IBAN: Bank account numbers\n"
            "  * Other: IP, DEVICE_ID, HEALTH, EMPLOYMENT, EDUCATION, LOCATION\n"
            "- Use entity_type from: PERSON, EMAIL, PHONE, ADDRESS, IT_FISCAL_CODE, IBAN, CREDIT_CARD, DATE_OF_BIRTH, PLACE_OF_BIRTH, IP, DEVICE_ID, HEALTH, EMPLOYMENT, EDUCATION, LOCATION, OTHER_ID\n"
        )
    
    base_prompt += (
        "\nExample with offset calculation:\n"
        "Input: \"Il mio nome è Mario Rossi e la mia email è mario@example.com\"\n"
        "Position: 0123456789012345678901234567890123456789012345678901234567890\n"
        "          Il mio nome è Mario Rossi e la mia email è mario@example.com\n"
        "          ^         ^^            ^\n"
        "          0         17 28         45\n"
        "Output: {\"entities\":[{\"start\":17,\"end\":28,\"entity_type\":\"PERSON\",\"text\":\"Mario Rossi\"},{\"start\":45,\"end\":61,\"entity_type\":\"EMAIL\",\"text\":\"mario@example.com\"}]}\n"
        "Note: Count each character including spaces. 'Mario Rossi' starts at position 17, ends at 28 (exclusive).\n\n"
        "IMPORTANT:\n"
        "- Scan the ENTIRE text carefully for ALL matches.\n"
        "- Return ALL entities you find, even if you're not 100% certain.\n"
        "- DO NOT return empty array if you found entities - approximate offsets are better than nothing!\n"
        "- If you find NO entities at all, return: {\"entities\":[]}\n"
        "- Your response must be valid JSON only - no markdown formatting, no code blocks, no explanations.\n"
        "- If computing exact offsets is difficult, use the 'text' field with the exact entity text found, and approximate the start/end positions.\n"
        "- The system can validate and correct offsets if needed, but it cannot work with an empty array.\n"
    )
    return base_prompt

SYSTEM_PROMPT = _build_system_prompt()

class LMStudioClient:
    def __init__(self, base_url: str = "http://localhost:1234", api_key: str = "", model: str = "gpt-oss-20b", timeout_s: float = 100.0, config: Optional[AnonymizationConfig] = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.system_prompt = _build_system_prompt(config)

    def extract_entities(self, text: str) -> List[LLMEntity]:
        url = f"{self.base_url}/v1/chat/completions"
        headers = {}
        # Only add Authorization header if API key is provided and not empty
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": text},
            ],
            "temperature": 0.0,
        }
        
        logger.debug("Extracting entities with model=%s url=%s", self.model, url)

        with httpx.Client(timeout=self.timeout_s) as client:
            r = client.post(url, headers=headers, json=payload)
            try:
                r.raise_for_status()
            except httpx.HTTPStatusError as exc:
                body = exc.response.text.strip()
                snippet = body[:1000] if body else "<empty body>"
                raise ValueError(
                    f"LLM endpoint returned {exc.response.status_code} for model '{self.model}' at '{url}'. "
                    f"Response body: {snippet}"
                ) from exc
            data = r.json()

            logger.debug("Raw response keys: %s", list(data.keys()))

        # Check for error in response
        if "error" in data:
            error_obj = data["error"]
            if isinstance(error_obj, dict):
                error_msg = error_obj.get("message", str(error_obj))
            else:
                error_msg = str(error_obj)
            raise ValueError(f"LLM API error: {error_msg}")

        # Validate response structure
        if "choices" not in data:
            raise ValueError(
                f"Unexpected API response format: missing 'choices' key. "
                f"Response keys: {list(data.keys())}. "
                f"Full response: {json.dumps(data, indent=2)}"
            )
        
        if not data["choices"] or len(data["choices"]) == 0:
            raise ValueError(
                f"Unexpected API response: 'choices' array is empty. "
                f"Full response: {json.dumps(data, indent=2)}"
            )
        
        choice = data["choices"][0]
        if "message" not in choice:
            raise ValueError(
                f"Unexpected API response format: missing 'message' in choice. "
                f"Choice keys: {list(choice.keys())}. "
                f"Full response: {json.dumps(data, indent=2)}"
            )
        
        if "content" not in choice["message"]:
            raise ValueError(
                f"Unexpected API response format: missing 'content' in message. "
                f"Message keys: {list(choice['message'].keys())}. "
                f"Full response: {json.dumps(data, indent=2)}"
            )

        content = choice["message"]["content"].strip()
        
        logger.debug("LLM response content length=%d", len(content))

        # Try to extract JSON from markdown code blocks if present
        if "```json" in content:
            start = content.find("```json") + 7
            end = content.find("```", start)
            if end != -1:
                content = content[start:end].strip()
        elif "```" in content:
            start = content.find("```") + 3
            end = content.find("```", start)
            if end != -1:
                content = content[start:end].strip()

        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as e:
            logger.debug("JSON decode error: %s. Attempting fallback extraction", e)
            # Try to find JSON object in the content
            start = content.find("{")
            end = content.rfind("}")
            if start != -1 and end != -1 and end > start:
                json_str = content[start:end+1]
                try:
                    parsed = json.loads(json_str)
                    logger.debug("Successfully extracted JSON via fallback")
                except json.JSONDecodeError:
                    raise ValueError(f"Could not parse JSON from LLM response. Error: {e}\nContent: {content[:500]}")
            else:
                raise ValueError(f"Could not find JSON object in LLM response. Error: {e}\nContent: {content[:500]}")

        logger.debug("Parsed entities payload count=%d", len(parsed.get("entities", [])))

        ents = parsed.get("entities", [])
        
        # Check if model identified entities in reasoning but returned empty
        if not ents and "reasoning" in choice.get("message", {}):
            reasoning = choice["message"].get("reasoning", "")
            if reasoning and any(keyword in reasoning.upper() for keyword in ["ENTITY", "FOUND", "IDENTIFY", "EXTRACT", "PHONE", "EMAIL", "ADDRESS", "PERSON", "NAME"]):
                logger.warning("Model reasoning suggests entities were found but entities array is empty")

        out: List[LLMEntity] = []
        for e in ents:
            try:
                out.append(LLMEntity.model_validate(e))
            except Exception:
                continue
        return out
