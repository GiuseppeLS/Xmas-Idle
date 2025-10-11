from dataclasses import dataclass

@dataclass
class UpgradeSystem:
    base_cost: float = 50.0
    cost_growth: float = 1.5
    level: int = 0
    multiplier_per_level: float = 1.2

    def current_cost(self) -> float:
        return self.base_cost * (self.cost_growth ** self.level)

    def total_multiplier(self) -> float:
        return self.multiplier_per_level ** self.level

    def try_buy(self, money: float) -> tuple[bool, float]:
        cost = self.current_cost()
        if money >= cost:
            self.level += 1
            return True, money - cost
        return False, money