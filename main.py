import pygame
from citybuilder.game_manager import GameManager

def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((960, 600), pygame.RESIZABLE)
    pygame.display.set_caption("Citybuilder")
    clock = pygame.time.Clock()

    game = GameManager(screen.get_size())
    game.load_game()  # try load on startup

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.save_game()  # autosave on quit
                running = False
            elif event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
                game.on_resize((event.w, event.h))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_s:
                    game.save_game()
                elif event.key == pygame.K_l:
                    game.load_game()
            else:
                game.handle_event(event)

        current_size = screen.get_size()
        if current_size != (game.screen_w, game.screen_h):
            game.on_resize(current_size)

        game.update(dt)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()