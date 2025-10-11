from dataclasses import dataclass

@dataclass
class RebirthSystem:
    count: int = 0
    per_rebirth_multiplier: float = 1.05

    def total_multiplier(self) -> float:
        return self.per_rebirth_multiplier ** self.count

    def do_rebirth(self) -> None:
        self.count += 1