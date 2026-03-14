from enum import Enum

from attrs import define, field


class AppState(Enum):
    IDLE = "idle"
    THINKING = "thinking"
    RESULT = "result"


@define
class LauncherState:
    query: str = field(default="")
    ai_result: str = field(default="")
    state: AppState = field(default=AppState.IDLE)
    is_connected: bool = field(default=False)
