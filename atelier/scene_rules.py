"""Decide which monitors run their Wallpaper Engine scene.

Pure function: the caller supplies the clock and the occupancy snapshot.
"""
from dataclasses import dataclass

HOLD_SECONDS = 5.0
DEBOUNCE_SECONDS = 0.3


@dataclass(frozen=True)
class Decision:
    live: frozenset[str]
    covered_since: dict[str, float]
    wake_at: float | None


def decide(now: float, wants: dict[str, str], occupied_now: dict[str, bool],
           covered_since: dict[str, float], live: frozenset[str], suspended: bool,
           hold: float = HOLD_SECONDS) -> Decision:
    """Return which monitors should be live, given the previous state.

    A monitor missing from `occupied_now` is disconnected and goes still at once.
    A covered monitor stays live until it has been covered for `hold` seconds;
    once it has gone still it stays still while covered. A free monitor is live.
    """
    new_live = set()
    new_since = {}
    wake_at = None
    for name, want in wants.items():
        if suspended or not want or name not in occupied_now:
            continue
        if not occupied_now[name]:
            new_live.add(name)
            continue
        since = covered_since.get(name, now)
        new_since[name] = since
        if now - since >= hold:
            continue
        if name in live:
            new_live.add(name)
            deadline = since + hold
            if wake_at is None or deadline < wake_at:
                wake_at = deadline
    return Decision(frozenset(new_live), new_since, wake_at)
