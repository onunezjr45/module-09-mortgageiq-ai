"""Runtime settings from environment, with validated defaults."""
import os
from pathlib import Path
from pydantic import BaseModel, Field

class Settings(BaseModel):
    data_dir: Path = Path("./data")
    ollama_url: str = "http://localhost:11434"
    model_name: str = "llama3.2:1b"
    embedding_model: str = "all-MiniLM-L6-v2"
    max_distance: float = Field(default=0.55, gt=0, le=2, allow_inf_nan=False)

    @classmethod
    def from_env(cls):
        """Allow Compose to override local development values."""
        return cls(**{k: os.environ[k.upper()] for k in cls.model_fields if k.upper() in os.environ})
