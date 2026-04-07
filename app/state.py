from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class State:
    last_sent_update_id: str | None = None


@dataclass(frozen=True, slots=True)
class StateStore:
    path: Path

    def load(self) -> State:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                v = data.get("last_sent_update_id")
                if isinstance(v, str) and v.strip():
                    return State(last_sent_update_id=v.strip())
            return State(last_sent_update_id=None)
        except FileNotFoundError:
            return State(last_sent_update_id=None)
        except Exception:
            # Corrupt state should not brick the service; start fresh.
            return State(last_sent_update_id=None)

    def save(self, state: State) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        payload: dict[str, Any] = {"last_sent_update_id": state.last_sent_update_id}

        tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, self.path)

