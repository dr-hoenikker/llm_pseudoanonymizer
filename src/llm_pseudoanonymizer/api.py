from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional, List
import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .lib import PseudonymizationPipeline
from .models import MappingStore, AnonymizedItem, RuntimeConfig

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)

logger = logging.getLogger(__name__)


def _runtime_config_from_env() -> RuntimeConfig:
    llm_model = os.getenv("LLM_MODEL")
    base_url = os.getenv("LLM_BASE_URL")
    entity_config_path = os.getenv("ENTITY_CONFIG_PATH")
    if not (llm_model and base_url and entity_config_path):
        raise RuntimeError(
            "Missing environment configuration. Set LLM_MODEL, LLM_BASE_URL, and ENTITY_CONFIG_PATH."
        )
    return RuntimeConfig(
        llm_model=llm_model,
        base_url=base_url,
        api_key=os.getenv("LLM_API_KEY", ""),
        entity_config_path=entity_config_path,
        timeout_s=float(os.getenv("LLM_TIMEOUT_S", "100.0")),
    )


class AnonymizeRequest(BaseModel):
    text: str = Field(..., description="Markdown text to anonymize")
    mapping: Optional[MappingStore] = Field(
        default=None,
        description="Optional mapping store to reuse/extend",
    )


class AnonymizeResponse(BaseModel):
    text: str = Field(..., description="Anonymized markdown text")
    mapping: MappingStore = Field(..., description="Updated mapping store")
    items: List[AnonymizedItem] = Field(
        default_factory=list,
        description="Detected items with pseudonyms",
    )


class DeanonymizeRequest(BaseModel):
    text: str = Field(..., description="Anonymized markdown text")
    mapping: MappingStore = Field(..., description="Mapping store to restore text")


class DeanonymizeResponse(BaseModel):
    text: str = Field(..., description="Restored original markdown text")


@lru_cache(maxsize=1)
def _get_pipeline() -> PseudonymizationPipeline:
    config_path = os.getenv("RUNTIME_CONFIG_PATH", "runtime.config.json")
    config_source = os.getenv("CONFIG_SOURCE", "file").lower()
    if config_source == "env":
        config = _runtime_config_from_env()
        logger.info("Loaded runtime config from environment variables")
    else:
        try:
            config = RuntimeConfig.load(config_path)
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"Runtime config not found at '{config_path}'. "
                "Set RUNTIME_CONFIG_PATH, or set CONFIG_SOURCE=env with env vars."
            ) from exc
        logger.info("Loaded runtime config from %s", config_path)
    return PseudonymizationPipeline(config)


app = FastAPI(title="LLM Pseudoanonymizer API", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.post("/anonymize", response_model=AnonymizeResponse)
def anonymize(req: AnonymizeRequest) -> AnonymizeResponse:
    try:
        pipeline = _get_pipeline()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    store = req.mapping or MappingStore()
    try:
        result = pipeline.anonymize(req.text, store)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return AnonymizeResponse(text=result.text, mapping=store, items=result.items)


@app.post("/deanonymize", response_model=DeanonymizeResponse)
def deanonymize(req: DeanonymizeRequest) -> DeanonymizeResponse:
    try:
        pipeline = _get_pipeline()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    try:
        restored = pipeline.deanonymize(req.text, req.mapping)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DeanonymizeResponse(text=restored)

