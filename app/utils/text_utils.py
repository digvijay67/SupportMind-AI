import tiktoken
import structlog

log = structlog.get_logger()

_enc = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = _enc
    return len(enc.encode(text))


def calculate_chunk_overlap(chunk_size: int, overlap_ratio: float = 0.2) -> int:
    return int(chunk_size * overlap_ratio)


def truncate_to_tokens(text: str, max_tokens: int, model: str = "gpt-4o-mini") -> str:
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = _enc
    tokens = enc.encode(text)
    if len(tokens) <= max_tokens:
        return text
    return enc.decode(tokens[:max_tokens])


def estimate_read_time_minutes(text: str, words_per_minute: int = 200) -> float:
    words = len(text.split())
    return round(words / words_per_minute, 1)
