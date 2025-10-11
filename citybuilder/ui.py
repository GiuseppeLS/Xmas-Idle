from __future__ import annotations
import pygame
from typing import Callable, Optional, Tuple

class Button:
    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        on_click: Callable[[], None],
        image: Optional[pygame.Surface] = None,
    ) -> None:
        self.rect = rect
        self.label = label
        self.on_click = on_click
        self.image = image
        self.hover = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.on_click()

    def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        color = (70, 70, 70) if not self.hover else (90, 90, 90)
        pygame.draw.rect(screen, color, self.rect, border_radius=6)
        pygame.draw.rect(screen, (30, 30, 30), self.rect, width=2, border_radius=6)
        if self.image:
            img_rect = self.image.get_rect(center=(self.rect.centerx, self.rect.centery - 8))
            screen.blit(self.image, img_rect)
            text_offset_y = 24
        else:
            text_offset_y = 0
        text_surf = font.render(self.label, True, (240, 240, 240))
        text_rect = text_surf.get_rect(center=(self.rect.centerx, self.rect.centery + text_offset_y))
        screen.blit(text_surf, text_rect)

class UIManager:
    def __init__(self, money_icon: pygame.Surface) -> None:
        self.buttons: list[Button] = []
        self.money_icon = money_icon
        self.font_small = pygame.font.SysFont("arial", 18)
        self.font = pygame.font.SysFont("arial", 20, bold=True)

    def add_button(self, button: Button) -> None:
        self.buttons.append(button)

    def handle_event(self, event: pygame.event.Event) -> None:
        for b in self.buttons:
            b.handle_event(event)

    def draw_topbar(
        self,
        screen: pygame.Surface,
        money: float,
        income_per_sec: float,
        upgrade_mult: float,
        rebirth_mult: float,
    ) -> None:
        bar_rect = pygame.Rect(0, 0, screen.get_width(), 48)
        pygame.draw.rect(screen, (25, 25, 25), bar_rect)
        pygame.draw.line(screen, (50, 50, 50), (0, 48), (screen.get_width(), 48))

        icon_rect = self.money_icon.get_rect()
        icon_rect.topleft = (12, 8)
        screen.blit(self.money_icon, icon_rect)

        text = f"{money:,.0f}   (+{income_per_sec:.1f}/s)   x{upgrade_mult:.2f} Upg  x{rebirth_mult:.2f} Rebirth"
        text_surf = self.font.render(text, True, (240, 240, 240))
        screen.blit(text_surf, (icon_rect.right + 8, 12))

    def draw_buttons(self, screen: pygame.Surface) -> None:
        for b in self.buttons:
            b.draw(screen, self.font_small)