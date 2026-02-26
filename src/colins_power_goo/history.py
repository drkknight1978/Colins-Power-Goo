from __future__ import annotations

from typing import List

import numpy as np

from .mesh import Mesh, MeshSnapshot


class MeshHistory:
    def __init__(self, capacity: int = 80) -> None:
        self.capacity = max(1, capacity)
        self._states: List[MeshSnapshot] = []
        self._index = -1

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return 0 <= self._index < len(self._states) - 1

    def reset(self, mesh: Mesh) -> None:
        self._states = [mesh.snapshot()]
        self._index = 0

    def commit(self, mesh: Mesh) -> None:
        snapshot = mesh.snapshot()
        if self._index >= 0:
            current = self._states[self._index]
            if np.array_equal(current.points, snapshot.points) and np.array_equal(
                current.locked,
                snapshot.locked,
            ):
                return

        if self._index < len(self._states) - 1:
            self._states = self._states[: self._index + 1]

        self._states.append(snapshot)
        if len(self._states) > self.capacity:
            excess = len(self._states) - self.capacity
            del self._states[:excess]
            self._index = max(0, self._index - excess)
        self._index = len(self._states) - 1

    def undo(self, mesh: Mesh) -> bool:
        if not self.can_undo:
            return False
        self._index -= 1
        mesh.restore(self._states[self._index])
        return True

    def redo(self, mesh: Mesh) -> bool:
        if not self.can_redo:
            return False
        self._index += 1
        mesh.restore(self._states[self._index])
        return True
