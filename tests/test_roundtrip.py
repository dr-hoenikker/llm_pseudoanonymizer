from llm_pseudoanonymizer.models import MappingStore, LLMEntity
from llm_pseudoanonymizer.engine import LLMPseudoAnonymizer

class FakeClient:
    def extract_entities(self, text: str):
        return [
            LLMEntity(start=text.find("Mario Rossi"), end=text.find("Mario Rossi")+len("Mario Rossi"), entity_type="PERSON", text="Mario Rossi"),
            LLMEntity(start=text.find("mario@example.com"), end=text.find("mario@example.com")+len("mario@example.com"), entity_type="EMAIL", text="mario@example.com"),
        ]

def test_roundtrip():
    text = "Ciao, sono Mario Rossi. Scrivimi a mario@example.com."
    store = MappingStore()
    engine = LLMPseudoAnonymizer(client=FakeClient())
    res = engine.anonymize_markdown(text, store)
    restored = engine.deanonymize_markdown(res.text, store)
    assert restored == text
