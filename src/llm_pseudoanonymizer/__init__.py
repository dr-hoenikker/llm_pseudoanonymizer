"""
LLM-based reversible pseudonymization library for Italian Markdown files.

High-level API:
    from llm_pseudoanonymizer import PseudonymizationPipeline, RuntimeConfig
    
    config = RuntimeConfig.load("runtime.config.json")
    pipeline = PseudonymizationPipeline(config)
    
    # Anonymize
    anonymized = pipeline.anonymize_file("input.md", "mapping.json")
    
    # Deanonymize
    restored = pipeline.deanonymize_file("anonymized.md", "mapping.json")

Low-level API:
    from llm_pseudoanonymizer import LLMPseudoAnonymizer, MappingStore, RuntimeConfig
    
    config = RuntimeConfig.load("runtime.config.json")
    engine = LLMPseudoAnonymizer()
    store = MappingStore()
    
    result = engine.anonymize_markdown(text, store)
    restored = engine.deanonymize_markdown(anonymized_text, store)
"""

__all__ = [
    'PseudonymizationPipeline',
    'LLMPseudoAnonymizer',
    'MappingStore',
    'RuntimeConfig',
    'AnonymizationConfig',
    'AnonymizeResult',
    'LLMEntity',
    'AnonymizedItem',
]

from .lib import PseudonymizationPipeline
from .engine import LLMPseudoAnonymizer
from .models import (
    MappingStore,
    RuntimeConfig,
    AnonymizationConfig,
    AnonymizeResult,
    LLMEntity,
    AnonymizedItem,
)
