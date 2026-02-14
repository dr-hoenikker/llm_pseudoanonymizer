from __future__ import annotations

from typing import List, Optional, Tuple
from .models import MappingStore, LLMEntity, AnonymizedItem, AnonymizeResult
from .llm_client import LMStudioClient

def _clamp(n: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, n))

def _validate_entity(e: LLMEntity, text: str) -> Optional[Tuple[int,int,str,str]]:
    n = len(text)
    start = _clamp(e.start, 0, n)
    end = _clamp(e.end, 0, n)
    
    # If we have entity text, try to find it in the input
    if e.text is not None and e.text.strip():
        # First, try the provided offsets
        if end > start:
            substr = text[start:end]
            if e.text == substr or e.text.strip() == substr.strip():
                et = (e.entity_type or "OTHER_ID").strip().upper().replace(" ", "_")
                return start, end, et, substr
        
        # If that doesn't work, search for the entity text in the original
        entity_text = e.text.strip()
        pos = text.find(entity_text)
        if pos != -1:
            start = pos
            end = pos + len(entity_text)
            et = (e.entity_type or "OTHER_ID").strip().upper().replace(" ", "_")
            return start, end, et, entity_text
        
        # Try case-insensitive search as fallback
        pos = text.lower().find(entity_text.lower())
        if pos != -1:
            start = pos
            end = pos + len(entity_text)
            et = (e.entity_type or "OTHER_ID").strip().upper().replace(" ", "_")
            return start, end, et, text[start:end]
        
        return None
    
    # No entity text provided, validate using offsets
    if end <= start:
        return None
    substr = text[start:end]
    et = (e.entity_type or "OTHER_ID").strip().upper().replace(" ", "_")
    return start, end, et, substr

class LLMPseudoAnonymizer:
    def __init__(self, client: Optional[LMStudioClient] = None):
        self.client = client or LMStudioClient()

    def detect(self, text: str) -> List[LLMEntity]:
        return self.client.extract_entities(text)

    def anonymize_markdown(self, text: str, store: MappingStore) -> AnonymizeResult:
        entities = self.detect(text)

        validated = []
        for e in entities:
            v = _validate_entity(e, text)
            if v is not None:
                validated.append(v)

        validated.sort(key=lambda t: (t[0], -(t[1]-t[0])))

        kept = []
        last_end = -1
        for (s,e,et,substr) in validated:
            if s < last_end:
                continue
            kept.append((s,e,et,substr))
            last_end = e

        items: List[AnonymizedItem] = []
        out = text
        for (s,e,et,substr) in reversed(kept):
            pseudo = store.get_or_create(et, substr)
            out = out[:s] + pseudo + out[e:]
            items.append(AnonymizedItem(start=s, end=e, entity_type=et, original_text=substr, pseudonym=pseudo))

        items = list(reversed(items))
        return AnonymizeResult(text=out, items=items)

    def deanonymize_markdown(self, anonymized_text: str, store: MappingStore) -> str:
        out = anonymized_text
        for et, revmap in store.reverse.items():
            pseudos = sorted(revmap.keys(), key=len, reverse=True)
            for pseudo in pseudos:
                out = out.replace(pseudo, revmap[pseudo])
        return out
