import os
import sys
import math
import random
import pygame

# -----------------------------
# Flappy Dragon — No assets needed
# Controls: SPACE / UP to flap, P to pause, R to restart, ESC to quit
# -----------------------------

WIDTH, HEIGHT = 480, 680
FPS = 60
GROUND_H = 90

# Colors
SKY_TOP = (30, 35, 70)
SKY_BOTTOM = (120, 180, 255)
GROUND_TOP = (70, 120, 60)
GROUND_BOTTOM = (30, 60, 30)
PIPE_GREEN = (45, 160, 75)
PIPE_DARK = (25, 100, 50)
WHITE = (245, 245, 245)
YELLOW = (255, 225, 120)
ORANGE = (255, 160, 90)
RED = (220, 60, 60)
SHADOW = (0, 0, 0, 90)

# Game params
GRAVITY = 0.38
FLAP_STRENGTH = -7.8
PIPE_GAP_BASE = 180
PIPE_GAP_MIN = 120
PIPE_SPAWN_MS = 1400
PIPE_SPEED_BASE = 3.2
PIPE_SPEED_MAX = 6.2
DIFFICULTY_RAMP_TIME = 90.0  # seconds to reach max speed / min gap

# Highscore file
HIGHSCORE_FILE = "highscore.txt"


def lerp(a, b, t):
    return a + (b - a) * max(0.0, min(1.0, t))


def load_highscore():
    try:
        with open(HIGHSCORE_FILE, 'r') as f:
            return int(f.read().strip())
    except Exception:
        return 0


def save_highscore(s):
    try:
        with open(HIGHSCORE_FILE, 'w') as f:
            f.write(str(int(s)))
    except Exception:
        pass


class Dragon:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vy = 0
        self.radius = 18
        self.alive = True
        self.flap_phase = 0.0
        self.shake = 0.0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.radius), int(self.y - self.radius), self.radius * 2, self.radius * 2)

    def flap(self):
        if self.alive:
            self.vy = FLAP_STRENGTH
            self.shake = 4.0

    def update(self, dt):
        self.vy += GRAVITY
        self.y += self.vy
        self.flap_phase += dt * 8.0 + max(-0.5, min(0.5, self.vy * 0.02))
        self.shake = max(0.0, self.shake - dt * 12)

    def draw(self, surf):
        # tiny camera shake
        ox = random.uniform(-self.shake, self.shake)
        oy = random.uniform(-self.shake, self.shake)
        cx, cy = int(self.x + ox), int(self.y + oy)

        # body
        pygame.draw.circle(surf, ORANGE, (cx, cy), self.radius)
        pygame.draw.circle(surf, RED, (cx + 4, cy + 3), self.radius - 8)

        # eye
        pygame.draw.circle(surf, WHITE, (cx + 8, cy - 5), 5)
        pygame.draw.circle(surf, (20, 20, 20), (cx + 9, cy - 5), 2)

        # beak / snout
        pygame.draw.polygon(
            surf,
            YELLOW,
            [(cx + self.radius, cy - 2), (cx + self.radius + 10, cy - 6), (cx + self.radius + 10, cy + 2)],
        )

        # wings (simple triangles flapping)
        amp = 10
        wing_offset = int(math.sin(self.flap_phase) * amp)
        left_wing = [(cx - 6, cy), (cx - 28, cy - 8 - wing_offset), (cx - 20, cy + 10 - wing_offset)]
        right_wing = [(cx - 2, cy + 6), (cx - 22, cy + 16 + wing_offset), (cx - 8, cy - 2 + wing_offset)]
        pygame.draw.polygon(surf, (255, 190, 120), left_wing)
        pygame.draw.polygon(surf, (255, 180, 100), right_wing)

        # tail
        tail = [(cx - self.radius - 6, cy + 2), (cx - self.radius - 20, cy), (cx - self.radius - 10, cy + 10)]
        pygame.draw.polygon(surf, ORANGE, tail)


class Pipe:
    WIDTH = 64

    def __init__(self, x, gap_y, gap_h, speed):
        self.x = x
        self.gap_y = gap_y
        self.gap_h = gap_h
        self.speed = speed
        self.passed = False

    def update(self):
        self.x -= self.speed

    def offscreen(self):
        return self.x + Pipe.WIDTH < -5

    def collides(self, rect: pygame.Rect):
        top_rect = pygame.Rect(int(self.x), 0, Pipe.WIDTH, int(self.gap_y - self.gap_h // 2))
        bot_rect = pygame.Rect(int(self.x), int(self.gap_y + self.gap_h // 2), Pipe.WIDTH, HEIGHT - GROUND_H - int(self.gap_y + self.gap_h // 2))
        return rect.colliderect(top_rect) or rect.colliderect(bot_rect)

    def draw(self, surf):
        x = int(self.x)
        gap_top = int(self.gap_y - self.gap_h // 2)
        gap_bottom = int(self.gap_y + self.gap_h // 2)

        # top pipe
        pygame.draw.rect(surf, PIPE_GREEN, (x, 0, Pipe.WIDTH, gap_top))
        pygame.draw.rect(surf, PIPE_DARK, (x, gap_top - 10, Pipe.WIDTH, 10))
        # bottom pipe
        pygame.draw.rect(surf, PIPE_GREEN, (x, gap_bottom, Pipe.WIDTH, HEIGHT - GROUND_H - gap_bottom))
        pygame.draw.rect(surf, PIPE_DARK, (x, gap_bottom, Pipe.WIDTH, 10))


class Parallax:
    def __init__(self):
        self.clouds = []
        for _ in range(5):
            self.clouds.append(
                [random.randint(0, WIDTH), random.randint(30, HEIGHT // 2), random.randint(30, 70), random.uniform(0.2, 0.6)]
            )
        self.hills_offset = 0.0

    def update(self, speed):
        for c in self.clouds:
            c[0] -= c[3]
            if c[0] < -c[2] * 2:
                c[0] = WIDTH + random.randint(0, 120)
                c[1] = random.randint(30, HEIGHT // 2)
                c[2] = random.randint(30, 70)
                c[3] = random.uniform(0.2, 0.6)
        self.hills_offset = (self.hills_offset + speed * 0.2) % WIDTH

    def draw_gradient_bg(self, surf):
        # vertical gradient sky
        for y in range(HEIGHT - GROUND_H):
            t = y / (HEIGHT - GROUND_H)
            r = int(lerp(SKY_TOP[0], SKY_BOTTOM[0], t))
            g = int(lerp(SKY_TOP[1], SKY_BOTTOM[1], t))
            b = int(lerp(SKY_TOP[2], SKY_BOTTOM[2], t))
            pygame.draw.line(surf, (r, g, b), (0, y), (WIDTH, y))

        # clouds
        for x, y, s, _v in self.clouds:
            pygame.draw.ellipse(surf, (255, 255, 255, 60), (x, y, s * 2, s))
            pygame.draw.ellipse(surf, (245, 245, 245, 60), (x + s // 2, y - s // 4, s * 2, s))

        # distant hills
        base_y = HEIGHT - GROUND_H - 40
        for i in range(3):
            offset = int(self.hills_offset * (0.3 + i * 0.15))
            color = (40 + i * 15, 90 + i * 10, 70 + i * 5)
            for k in range(-1, 3):
                cx = k * WIDTH - offset
                pygame.draw.circle(surf, color, (cx + WIDTH // 2, base_y + 20), 200 + i * 30)

    def draw_ground(self, surf, scroll):
        # gradient ground
        for y in range(HEIGHT - GROUND_H, HEIGHT):
            t = (y - (HEIGHT - GROUND_H)) / (GROUND_H)
            r = int(lerp(GROUND_TOP[0], GROUND_BOTTOM[0], t))
            g = int(lerp(GROUND_TOP[1], GROUND_BOTTOM[1], t))
            b = int(lerp(GROUND_TOP[2], GROUND_BOTTOM[2], t))
            pygame.draw.line(surf, (r, g, b), (0, y), (WIDTH, y))
        # repeating grass blades
        for i in range(0, WIDTH + 40, 20):
            x = int((i - scroll * 2) % (WIDTH + 40)) - 20
            pygame.draw.polygon(surf, (40, 120, 50), [(x, HEIGHT - 10), (x + 6, HEIGHT - 24), (x + 12, HEIGHT - 10)])


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Flappy Bird")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 28)
        self.bigfont = pygame.font.SysFont("consolas", 48, bold=True)
        self.smfont = pygame.font.SysFont("consolas", 20)

        self.reset()

    def reset(self):
        self.dragon = Dragon(120, HEIGHT // 2)
        self.pipes = []
        self.score = 0
        self.highscore = load_highscore()
        self.running = True
        self.paused = False
        self.scroll = 0.0
        self.elapsed = 0.0
        self.spawn_timer = 0
        self.pipe_gap = PIPE_GAP_BASE
        self.pipe_speed = PIPE_SPEED_BASE
        self.parallax = Parallax()

    def spawn_pipe(self):
        gap_y = random.randint(120, HEIGHT - GROUND_H - 120)
        self.pipes.append(Pipe(WIDTH + 10, gap_y, int(self.pipe_gap), self.pipe_speed))

    def difficulty_update(self):
        t = min(1.0, self.elapsed / DIFFICULTY_RAMP_TIME)
        self.pipe_speed = lerp(PIPE_SPEED_BASE, PIPE_SPEED_MAX, t)
        self.pipe_gap = lerp(PIPE_GAP_BASE, PIPE_GAP_MIN, t)

    def handle_input(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE,):
                    self.running = False
                if e.key in (pygame.K_SPACE, pygame.K_UP):
                    if not self.dragon.alive:
                        self.reset()
                    else:
                        self.dragon.flap()
                if e.key == pygame.K_r:
                    self.reset()
                if e.key == pygame.K_p:
                    self.paused = not self.paused

    def update(self, dt):
        if self.paused:
            return

        self.elapsed += dt
        self.difficulty_update()

        self.dragon.update(dt)
        self.scroll = (self.scroll + self.pipe_speed) % WIDTH
        self.parallax.update(self.pipe_speed)

        # spawn pipes
        self.spawn_timer += self.clock.get_time()
        if self.spawn_timer >= PIPE_SPAWN_MS:
            self.spawn_timer = 0
            self.spawn_pipe()

        # update pipes
        for p in self.pipes:
            p.speed = self.pipe_speed
            p.update()

        # remove offscreen
        self.pipes = [p for p in self.pipes if not p.offscreen()]

        # collisions & scoring
        if self.dragon.y + self.dragon.radius >= HEIGHT - GROUND_H:
            self.dragon.alive = False
        if self.dragon.y - self.dragon.radius <= 0:
            self.dragon.y = self.dragon.radius
            self.vy = 0

        for p in self.pipes:
            if p.collides(self.dragon.rect):
                self.dragon.alive = False
            if not p.passed and p.x + Pipe.WIDTH < self.dragon.x:
                p.passed = True
                self.score += 1

        # stop scrolling on death
        if not self.dragon.alive:
            if self.score > self.highscore:
                self.highscore = self.score
                save_highscore(self.highscore)

    def draw_text_center(self, text, y, font, color=WHITE, shadow=True):
        surf = font.render(text, True, color)
        x = WIDTH // 2 - surf.get_width() // 2
        if shadow:
            sh = font.render(text, True, (0, 0, 0))
            self.screen.blit(sh, (x + 2, y + 2))
        self.screen.blit(surf, (x, y))

    def draw(self):
        self.parallax.draw_gradient_bg(self.screen)

        # pipes
        for p in self.pipes:
            p.draw(self.screen)

        # ground
        self.parallax.draw_ground(self.screen, self.scroll)

        # dragon on top of ground
        self.dragon.draw(self.screen)

        # HUD
        self.draw_text_center(f"Score: {self.score}", 16, self.font)
        hs_text = self.smfont.render(f"Best: {self.highscore}", True, WHITE)
        self.screen.blit(hs_text, (10, 10))

        # status messages
        if not self.dragon.alive:
            self.draw_text_center("Game Over", HEIGHT // 2 - 40, self.bigfont)
            self.draw_text_center("Press SPACE to retry", HEIGHT // 2 + 10, self.font)
        elif self.paused:
            self.draw_text_center("Paused — press P", HEIGHT // 2 - 10, self.bigfont)
        elif self.elapsed < 2.0 and self.score == 0:
            self.draw_text_center("Flap with SPACE / ↑", HEIGHT // 2 - 10, self.font)

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self.handle_input()
            if self.dragon.alive:
                self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()


if __name__ == "__main__":
    try:
        Game().run()
    except Exception as e:
        print("Error:", e)
        pygame.quit()
        sys.exit(1)
