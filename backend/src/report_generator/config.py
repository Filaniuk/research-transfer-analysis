import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))

LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://hub.nhr.fau.de/api/llmgw/v1")
LLM_BASE_MODEL = os.environ.get("LLM_BASE_MODEL", "deepseek-ai/DeepSeek-V4-Flash-0731")
VISION_MODEL = os.environ.get("VISION_MODEL", "moonshotai/Kimi-K2.6")
VISION_WORKERS = int(os.environ.get("VISION_WORKERS", "8"))
