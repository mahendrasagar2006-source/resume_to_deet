from functools import lru_cache

import config


def dependencies_available() -> tuple:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except Exception as exc:
        return False, str(exc)
    return True, ""


def model_status() -> dict:
    if not config.USE_TRANSFORMER:
        return {"enabled": False, "available": False, "model": config.TRANSFORMER_MODEL, "reason": "disabled by configuration"}
    available, reason = dependencies_available()
    return {
        "enabled": True,
        "available": available,
        "model": config.TRANSFORMER_MODEL,
        "reason": reason,
    }


@lru_cache(maxsize=1)
def load_pipeline():
    from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline

    tokenizer = AutoTokenizer.from_pretrained(config.TRANSFORMER_MODEL)
    model = AutoModelForTokenClassification.from_pretrained(config.TRANSFORMER_MODEL)
    return pipeline(
        "token-classification",
        model=model,
        tokenizer=tokenizer,
        aggregation_strategy="simple",
    )


def _chunks(text: str, size: int, overlap: int = 100):
    text = text or ""
    if len(text) <= size:
        yield 0, text
        return
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        yield start, text[start:end]
        if end == len(text):
            break
        start = max(0, end - overlap)


def run_ner(text: str) -> list:
    if not config.USE_TRANSFORMER:
        return []

    pipe = load_pipeline()
    entities = []
    for offset, chunk in _chunks(text, config.NER_CHUNK_CHARS):
        for entity in pipe(chunk):
            label = entity.get("entity_group") or entity.get("entity") or ""
            entities.append(
                {
                    "word": entity.get("word", "").strip(),
                    "label": label.upper(),
                    "score": float(entity.get("score", 0.0)),
                    "start": offset + int(entity.get("start", 0)),
                    "end": offset + int(entity.get("end", 0)),
                }
            )
    return entities
