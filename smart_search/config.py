from typing import Optional
from pydantic import BaseModel, Field


class LauncherConfig(BaseModel):
    window_width: int = Field(default=480, ge=300, le=900)
    window_opacity: float = Field(default=0.97, ge=0.5, le=1.0)
    ai_max_tokens: int = Field(default=300, ge=50, le=2000)
    lm_studio_host: str = Field(default="localhost:1234")
    model_id: Optional[str] = Field(default=None)
    theme_bg: str = Field(default="#3c3c3c")
    theme_close: str = Field(default="#e05555")
