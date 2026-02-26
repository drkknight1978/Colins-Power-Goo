from __future__ import annotations

from enum import Enum


class Tool(str, Enum):
    PULL = "pull"
    PUSH = "push"
    TWIRL = "twirl"
    PINCH = "pinch"
    BULGE = "bulge"
    FREEZE = "freeze"
