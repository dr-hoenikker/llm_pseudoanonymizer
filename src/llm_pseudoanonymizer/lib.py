"""
High-level library API for LLM-based pseudonymization.

Example usage:
    from llm_pseudoanonymizer import PseudonymizationPipeline, RuntimeConfig
    
    # Load configuration
    config = RuntimeConfig.load("runtime.config.json")
    
    # Create pipeline
    pipeline = PseudonymizationPipeline(config)
    
    # Anonymize text
    anonymized = pipeline.anonymize_file("input.md", "mapping.json")
    
    # Deanonymize text
    restored = pipeline.deanonymize_file("anonymized.md", "mapping.json")
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional
import json

from .models import RuntimeConfig, MappingStore, AnonymizationConfig, AnonymizeResult
from .engine import LLMPseudoAnonymizer
from .llm_client import LMStudioClient


class PseudonymizationPipeline:
    """
    High-level API for pseudonymization workflows.
    
    This class encapsulates the anonymization and deanonymization flows,
    handling file I/O, configuration loading, and state management.
    
    Args:
        config: RuntimeConfig with LLM settings and entity configuration path
    """
    
    def __init__(self, config: RuntimeConfig):
        """Initialize pipeline with runtime configuration."""
        self.config = config
        
        # Load entity configuration
        entity_config_path = Path(config.entity_config_path)
        if not entity_config_path.exists():
            raise FileNotFoundError(f"Entity configuration file not found: {entity_config_path}")
        self.entity_config = AnonymizationConfig.load(str(entity_config_path))
        
        # Initialize LLM client
        self.client = LMStudioClient(
            base_url=config.base_url,
            api_key=config.api_key,
            model=config.llm_model,
            timeout_s=config.timeout_s,
            config=self.entity_config
        )
        
        # Initialize engine
        self.engine = LLMPseudoAnonymizer(client=self.client)
    
    def anonymize(self, text: str, store: Optional[MappingStore] = None) -> AnonymizeResult:
        """
        Anonymize text and return result with pseudonyms.
        
        Args:
            text: Input text to anonymize
            store: Existing MappingStore (creates new one if None)
            
        Returns:
            AnonymizeResult with anonymized text and items list
        """
        if store is None:
            store = MappingStore()
        
        return self.engine.anonymize_markdown(text, store)
    
    def deanonymize(self, anonymized_text: str, store: MappingStore) -> str:
        """
        Deanonymize text using a mapping store.
        
        Args:
            anonymized_text: Text with pseudonyms (e.g., <PERSON_0>)
            store: MappingStore with pseudonym mappings
            
        Returns:
            Restored original text
        """
        return self.engine.deanonymize_markdown(anonymized_text, store)
    
    def anonymize_file(
        self,
        input_path: str,
        mapping_path: str,
        output_path: Optional[str] = None,
        meta_path: Optional[str] = None,
    ) -> str:
        """
        Anonymize a Markdown file and save results.
        
        Args:
            input_path: Path to input Markdown file
            mapping_path: Path to save/update mapping JSON
            output_path: Path to save anonymized file (default: input_path.anonymized.md)
            meta_path: Optional path to save anonymization items JSON
            
        Returns:
            Anonymized text
        """
        input_file = Path(input_path)
        if not input_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        # Default output path
        if output_path is None:
            output_path = str(input_file.parent / f"{input_file.stem}.anonymized.md")
        
        # Load or create mapping store
        mapping_file = Path(mapping_path)
        store = MappingStore.load(str(mapping_file)) if mapping_file.exists() else MappingStore()
        
        # Read input text
        text = input_file.read_text(encoding="utf-8")
        
        # Anonymize
        result = self.anonymize(text, store)
        
        # Save output
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(result.text, encoding="utf-8")
        
        # Save mapping
        mapping_file.parent.mkdir(parents=True, exist_ok=True)
        store.save(str(mapping_file))
        
        # Save metadata if requested
        if meta_path is not None:
            meta_file = Path(meta_path)
            meta_file.parent.mkdir(parents=True, exist_ok=True)
            meta_file.write_text(
                json.dumps([i.model_dump() for i in result.items], ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
        
        return result.text
    
    def deanonymize_file(
        self,
        anonymized_path: str,
        mapping_path: str,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Deanonymize a Markdown file and save result.
        
        Args:
            anonymized_path: Path to anonymized Markdown file
            mapping_path: Path to mapping JSON
            output_path: Path to save restored file (default: anonymized_path.restored.md)
            
        Returns:
            Restored original text
        """
        anonymized_file = Path(anonymized_path)
        if not anonymized_file.exists():
            raise FileNotFoundError(f"Anonymized file not found: {anonymized_path}")
        
        mapping_file = Path(mapping_path)
        if not mapping_file.exists():
            raise FileNotFoundError(f"Mapping file not found: {mapping_path}")
        
        # Default output path
        if output_path is None:
            output_path = str(anonymized_file.parent / f"{anonymized_file.stem}.restored.md")
        
        # Load mapping and text
        store = MappingStore.load(str(mapping_file))
        anonymized_text = anonymized_file.read_text(encoding="utf-8")
        
        # Deanonymize
        restored = self.deanonymize(anonymized_text, store)
        
        # Save output
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(restored, encoding="utf-8")
        
        return restored
