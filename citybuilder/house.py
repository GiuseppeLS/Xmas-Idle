from __future__ import annotations
import pygame
from dataclasses import dataclass
from typing import Tuple

@dataclass
class House:
    position: Tuple[int, int]
    image: pygame.Surface

    BASE_INCOME_PER_SECOND: float = 1.0

    def draw(self, screen: pygame.Surface) -> None:
        rect = self.image.get_rect(topleft=self.position)
        screen.blit(self.image, rect)