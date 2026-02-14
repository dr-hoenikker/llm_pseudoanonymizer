from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Dict, Optional, List
import uuid

class MappingStore(BaseModel):
    forward: Dict[str, Dict[str, str]] = Field(default_factory=dict)
    reverse: Dict[str, Dict[str, str]] = Field(default_factory=dict)
    counters: Dict[str, int] = Field(default_factory=dict)

    def get_or_create(self, entity_type: str, original: str) -> str:
        self.forward.setdefault(entity_type, {})
        self.reverse.setdefault(entity_type, {})
        self.counters.setdefault(entity_type, 0)

        if original in self.forward[entity_type]:
            return self.forward[entity_type][original]

        # Use a unique id for each new entity value.
        unique_id = uuid.uuid4().hex
        pseudo = f"<{entity_type}_{unique_id}>"

        self.forward[entity_type][original] = pseudo
        self.reverse[entity_type][pseudo] = original
        return pseudo

    def lookup_original(self, entity_type: str, pseudonym: str) -> Optional[str]:
        return self.reverse.get(entity_type, {}).get(pseudonym)

    @classmethod
    def load(cls, path: str) -> "MappingStore":
        import json
        with open(path, "r", encoding="utf-8") as f:
            return cls.model_validate(json.load(f))

    def save(self, path: str) -> None:
        import json, os
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, ensure_ascii=False, indent=2)

class LLMEntity(BaseModel):
    start: int
    end: int
    entity_type: str
    text: Optional[str] = None
    confidence: Optional[float] = None

class AnonymizedItem(BaseModel):
    start: int
    end: int
    entity_type: str
    original_text: str
    pseudonym: str

class AnonymizeResult(BaseModel):
    text: str
    items: List[AnonymizedItem]

class EntityDefinition(BaseModel):
    type: str
    description: str
    examples: List[str]

class AnonymizationConfig(BaseModel):
    entities: List[EntityDefinition] = Field(default_factory=list)

    @classmethod
    def load(cls, path: str) -> "AnonymizationConfig":
        import json
        with open(path, "r", encoding="utf-8") as f:
            return cls.model_validate(json.load(f))


class RuntimeConfig(BaseModel):
    """User-facing configuration for pseudonymization workflows"""
    llm_model: str = Field(default="gpt-oss-20b", description="LLM model name in LM Studio")
    base_url: str = Field(default="http://localhost:1234", description="LM Studio API endpoint")
    api_key: str = Field(default="", description="API key for LM Studio (empty if not required)")
    entity_config_path: str = Field(description="Path to entity definitions JSON file")
    timeout_s: float = Field(default=100.0, description="LLM API timeout in seconds")
    
    @classmethod
    def load(cls, path: str) -> "RuntimeConfig":
        import json
        with open(path, "r", encoding="utf-8") as f:
            return cls.model_validate(json.load(f))
    
    def save(self, path: str) -> None:
        import json, os
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, ensure_ascii=False, indent=2)

