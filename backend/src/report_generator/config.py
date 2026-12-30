import os
from pathlib import Path


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        key, separator, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        if separator and key and not key.startswith("#"):
            os.environ.setdefault(key, value.strip().strip("\"'"))


load_env_file(Path(__file__).resolve().parents[2] / ".env")

LOCAL_DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://hub.nhr.fau.de/api/llmgw/v1")
LLM_BASE_MODEL = os.environ.get("LLM_BASE_MODEL", "Qwen/Qwen3.6-35B-A3B-FP8")
VISION_MODEL = os.environ.get("VISION_MODEL", "mistralai/Mistral-Medium-3.5-128B")
SECOND_VISION_MODEL = os.environ.get("SECOND_VISION_MODEL", "GaleneAI/Magistral-Small-2509-FP8-Dynamic")
LLM_WORKERS = int(os.environ.get("LLM_WORKERS", "32"))
MAIN_TEMPERATURE = float(os.environ.get("MAIN_TEMPERATURE", "0.45"))
COMPETITOR_TEMPERATURE = float(os.environ.get("COMPETITOR_TEMPERATURE", "0.65"))
SEARCH_URL = os.environ.get("SEARCH_URL", "http://siftdog:8100")
