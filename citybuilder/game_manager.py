from __future__ import annotations
import pygame
import random
import time
import os
from typing import Tuple, List, Dict, Optional

from .asset_loader import AssetLoader
from .save_system import save_state, load_state, delete_save

# ========== SHOP SYSTEM ==========
class ShopItem:
	def __init__(self, name: str, description: str, base_cost: float, cost_growth: float,
				 image: pygame.Surface, effect_type: str, icon_color: Tuple[int, int, int] = None):
		self.name = name
		self.description = description
		self.base_cost = base_cost
		self.cost_growth = cost_growth
		self.image = image
		self.effect_type = effect_type  # "autoclicker", "click_power", "income_boost"
		self.level = 0
		self.icon_color = icon_color or (200, 200, 200)  # For custom icons

	def get_cost(self) -> float:
		return self.base_cost * (self.cost_growth ** self.level)

	def can_afford(self, money: float) -> bool:
		return money >= self.get_cost()

	def buy(self, money: float) -> bool:
		if self.can_afford(money):
			money -= self.get_cost()
			self.level += 1
			return True
		return False

# ========== FLOATING TEXT ==========
class FloatingText:
	def __init__(self, text: str, position: Tuple[float, float], color: Tuple[int, int, int],
				 lifetime: float = 2.0, speed: float = -50.0):
		self.text = text
		self.position = list(position)
		self.color = color
		self.lifetime = lifetime
		self.speed = speed
		self.age = 0.0
		self.surface = None

	def update(self, dt: float) -> bool:
		self.age += dt
		self.position[1] += self.speed * dt
		return self.age >= self.lifetime

	def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
		if self.surface is None:
			self.surface = font.render(self.text, True, self.color)
		alpha = max(0, 255 - int((self.age / self.lifetime) * 255))
		if alpha > 0:
			temp_surf = self.surface.copy()
			temp_surf.set_alpha(alpha)
			screen.blit(temp_surf, self.position)

# ========== CLICK ANIMATION ==========
class ClickAnimation:
	def __init__(self, position: Tuple[float, float]):
		self.position = list(position)
		self.age = 0.0
		self.lifetime = 0.3
		self.radius = 20.0

	def update(self, dt: float) -> bool:
		self.age += dt
		return self.age >= self.lifetime

	def draw(self, screen: pygame.Surface) -> None:
		if self.age < self.lifetime:
			progress = self.age / self.lifetime
			current_radius = self.radius * (1 + progress * 2)
			alpha = int(255 * (1 - progress))
			color = (255, 255, 0, alpha)  # Yellow circle with alpha

			surface = pygame.Surface((int(current_radius * 2), int(current_radius * 2)), pygame.SRCALPHA)
			pygame.draw.circle(surface, color, (int(current_radius), int(current_radius)), int(current_radius), 3)
			screen.blit(surface, (self.position[0] - current_radius, self.position[1] - current_radius))


class GameManager:
	def __init__(self, screen_size: Tuple[int, int]) -> None:
		self.screen_w, self.screen_h = screen_size
		self.prev_screen_w, self.prev_screen_h = self.screen_w, self.screen_h

		# Assets
		self.loader = AssetLoader()
		self.background_base = self.loader.load("background")
		self.money_icon = self.loader.load("money", (28, 28))
		self.upgrade_icon = self.loader.load("upgrade", (22, 22))
		self.rebirth_icon = self.loader.load("rebirth", (22, 22))
		self.cursor_icon = self.loader.load("cursor", (32, 32))
		self.gift_icon = self.loader.load("gift")
		self.gift2_icon = self.loader.load("gift2")

		# Load house images (support multiple house levels)
		self.house_images_base = []
		self.house_images_scaled = []
		# Load house images: house.jpg, house,2.jpg, house,3.jpg, house,4.jpg, house,5.jpg, etc.
		for i in range(1, 21):  # house.jpg, house,2.jpg, ..., house,20.jpg
			try:
				if i == 1:
					img_key = "house"
				else:
					img_key = f"house,{i}"
				house_img = self.loader.load(img_key)
				self.house_images_base.append(house_img)
				self.house_images_scaled.append(None)  # Will be set in _scale_house_assets
			except:
				break  # Stop if we can't find the next house image
		print(f"[Assets] Loaded {len(self.house_images_base)} house images")

		# Scaled visuals
		self.background = None
		self.bg_pos = (0, 0)
		self.house_img = None
		self.house_animation_timer = 0.0
		self.smoke_particles = []

		# Scaled gift sprites for the gift event
		self.gift_icon_scaled = None
		self.gift2_icon_scaled = None

		# Game state
		self.money: float = 50.0
		self.topbar_h = 48

		# Single house system
		self.house_level: int = 1
		self.house_upgrade_cost: float = 100.0
		self.house_upgrade_growth: float = 1.8
		self.house_income_growth_rate: float = 1.05
		self.house_rect: pygame.Rect = None

		# Hire Resident system
		self.residents: int = 0
		self.resident_cost: float = 15.0
		self.resident_cost_growth: float = 1.15
		self.income_per_resident: float = 1.0

		# Fonts
		self.font = pygame.font.SysFont("arial", 20, bold=True)
		self.small_font = pygame.font.SysFont("arial", 16)
		self.big_font = pygame.font.SysFont("arial", 26, bold=True)

		# Passive upgrade
		self.upgrade_level = 0
		self.upgrade_cost = 50.0
		self.upgrade_growth = 1.5
		self.upgrade_mult_per_level = 1.2

		# Rebirth (cheaper start; doubles each purchase)
		self.rebirth_count = 0
		self.rebirth_mult_per = 1.05
		self.rebirth_cost_base = 50_000.0
		self.rebirth_cost_growth = 2.0

		# Click income
		self.click_base = 1.0
		self.click_level = 0
		self.click_mult_per_level = 1.25
		self.click_upgrade_cost = 20.0
		self.click_upgrade_growth = 1.6

		# Weather events - Tick-based system
		self.rain_active = False
		self.rain_start_time = 0.0
		self.rain_duration = 0.0
		self.rain_intensity = 0.0  # 0.0 to 1.0
		self.rain_drops: List[Tuple[float, float, float]] = []  # (x, y, speed)

		# Snowfall event
		self.snow_active = False
		self.snow_start_time = 0.0
		self.snowflake_particles: List[Tuple[float, float, float]] = []  # (x, y, speed)

		# Tick system for weather events
		self.tick_interval = 60.0  # 1 minute in seconds
		self.time_since_last_tick = 0.0
		self.rain_chance_per_tick = 0.30  # 30% chance per tick
		self.snow_chance_per_tick = 0.20  # 20% chance per tick
		self.gift_chance_per_tick = 0.05  # 5% chance per tick (independent)
		
		# Sound system
		self.rain_sound = None
		self.snow_sound = None
		self.game_music = None
		self.music_playing = False
		self.rain_sound_playing = False
		self.snow_sound_playing = False
		self._load_sounds()

		# Menu / confirmation modal
		self.menu_open = False
		self.confirm_reset_open = False

		# ========== SHOP SYSTEM ==========
		# Shop UI state
		self.shop_open = False

		# Shop button in bottom-right
		self.btn_shop = pygame.Rect(self.screen_w - 200, self.screen_h - 80, 180, 60)

		# Shop items
		self.shop_items: List[ShopItem] = []

		# Initialize shop items
		self._init_shop_items()

		# Autoclicker system
		self.autoclicker_timer = 0.0
		self.autoclicker_interval = 1.0  # Base interval in seconds (gets shorter with upgrades)

		# Click power upgrade (shop)
		self.click_power_level = 0

		# Income boost upgrade (shop)
		self.income_boost_level = 0

		# ========== ANIMATIONS ==========
		# Click animations
		self.click_animations: List[ClickAnimation] = []

		# Floating text
		self.floating_texts: List[FloatingText] = []

		# UI layout and initial scaling
		self._rebuild_layout()
		self._scale_background_cover()
		self._scale_house_assets(initial=True)
		self._scale_gift_assets(initial=True)

	def _init_shop_items(self) -> None:
		"""Initialize shop items with their properties"""
		# Autoclicker - uses cursor icon, costs increase exponentially
		autoclicker = ShopItem(
			name="Autoclicker",
			description="Automatically clicks the house every few seconds",
			base_cost=140.0,  # Increased by 40%
			cost_growth=2.0,
			image=self.cursor_icon,
			effect_type="autoclicker"
		)

		# Click Power - custom colored icon for visual distinction
		click_power_icon = pygame.Surface((32, 32), pygame.SRCALPHA)
		pygame.draw.circle(click_power_icon, (255, 100, 100), (16, 16), 14)  # Red circle
		pygame.draw.circle(click_power_icon, (255, 200, 200), (16, 16), 8)   # Lighter center

		click_power = ShopItem(
			name="Click Power",
			description="Increases value per manual click",
			base_cost=70.0,  # Increased by 40%
			cost_growth=1.8,
			image=click_power_icon,
			effect_type="click_power",
			icon_color=(255, 100, 100)
		)

		# Income Boost - different color scheme
		income_boost_icon = pygame.Surface((32, 32), pygame.SRCALPHA)
		pygame.draw.rect(income_boost_icon, (100, 200, 100), (4, 4, 24, 24))  # Green rectangle
		pygame.draw.circle(income_boost_icon, (200, 255, 200), (16, 16), 6)   # Light center dot

		income_boost = ShopItem(
			name="Income Boost",
			description="Increases passive income slightly",
			base_cost=105.0,  # Increased by 40%
			cost_growth=1.9,
			image=income_boost_icon,
			effect_type="income_boost",
			icon_color=(100, 200, 100)
		)

		self.shop_items = [autoclicker, click_power, income_boost]

		# ========== GIFT EVENT INITIALIZATION ==========
		# Gift event particles (falling gift sprites)
		self.gift_particles: List[Tuple[float, float, float, int]] = []  # (x, y, speed, gift_type: 0=gift.jpg, 1=gift2.jpg)
		self.gift_event_active = False
		self.gift_event_start_time = 0.0
		self.gift_event_duration = 120.0  # 120 seconds as requested
		self.gift_event_total_money = 0.0  # Track total money earned during gift event
		self.gift_event_summary_text = None  # Will be set at end of event

	def _load_sounds(self) -> None:
		"""Load sound files for rain, snow and background music"""
		try:
			# Get the project root directory
			base_dir = getattr(__import__('sys'), '_MEIPASS', None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

			# Load rain sound
			rain_path = os.path.join(base_dir, "Citybuilder", "Sound", "Weather", "rain.mp3")
			if os.path.exists(rain_path):
				self.rain_sound = pygame.mixer.Sound(rain_path)
				print(f"[Sound] Loaded rain sound: {rain_path}")
			else:
				print(f"[Sound] Rain sound not found: {rain_path}")

			# Load snow sound
			snow_path = os.path.join(base_dir, "Citybuilder", "Sound", "Weather", "snow.mp3")
			if os.path.exists(snow_path):
				self.snow_sound = pygame.mixer.Sound(snow_path)
				print(f"[Sound] Loaded snow sound: {snow_path}")
			else:
				print(f"[Sound] Snow sound not found: {snow_path}")

			# Load game music
			music_path = os.path.join(base_dir, "Citybuilder", "Sound", "Music", "gamemusic.mp3")
			if os.path.exists(music_path):
				self.game_music = music_path
				print(f"[Sound] Loaded game music: {music_path}")
			else:
				print(f"[Sound] Game music not found: {music_path}")

			# Load gift event jingle
			jingle_path = os.path.join(base_dir, "Citybuilder", "Sound", "Weather", "jingle.mp3")
			if os.path.exists(jingle_path):
				self.jingle_sound = pygame.mixer.Sound(jingle_path)
				print(f"[Sound] Loaded jingle sound: {jingle_path}")
			else:
				self.jingle_sound = None
				print(f"[Sound] Jingle sound not found: {jingle_path}")

		except Exception as e:
			print(f"[Sound] Failed to load sounds: {e}")
			self.jingle_sound = None

	def _start_background_music(self) -> None:
		"""Start playing background music if available"""
		if self.game_music and not self.music_playing:
			try:
				pygame.mixer.music.load(self.game_music)
				pygame.mixer.music.play(-1)  # Loop indefinitely
				pygame.mixer.music.set_volume(0.3)  # Lower volume for background
				self.music_playing = True
				print("[Sound] Started background music")
			except Exception as e:
				print(f"[Sound] Failed to start music: {e}")

	def _stop_background_music(self) -> None:
		"""Stop background music"""
		if self.music_playing:
			pygame.mixer.music.stop()
			self.music_playing = False
			print("[Sound] Stopped background music")

	def _start_rain_sound(self) -> None:
		"""Start playing rain sound if available"""
		if self.rain_sound and not self.rain_sound_playing:
			try:
				self.rain_sound.play(-1)  # Loop indefinitely
				self.rain_sound.set_volume(0.4 * self.rain_intensity)  # Volume based on intensity
				self.rain_sound_playing = True
				print("[Sound] Started rain sound")
			except Exception as e:
				print(f"[Sound] Failed to start rain sound: {e}")

	def _stop_rain_sound(self) -> None:
		"""Stop rain sound"""
		if self.rain_sound_playing:
			self.rain_sound.stop()
			self.rain_sound_playing = False
			print("[Sound] Stopped rain sound")

	def _start_snow_sound(self) -> None:
		"""Start playing snow sound if available"""
		if self.snow_sound and not self.snow_sound_playing:
			try:
				self.snow_sound.play(-1)  # Loop indefinitely
				self.snow_sound.set_volume(0.3)  # Lower, consistent volume for snow
				self.snow_sound_playing = True
				print("[Sound] Started snow sound")
			except Exception as e:
				print(f"[Sound] Failed to start snow sound: {e}")

	def _stop_snow_sound(self) -> None:
		"""Stop snow sound"""
		if self.snow_sound_playing:
			self.snow_sound.stop()
			self.snow_sound_playing = False
			print("[Sound] Stopped snow sound")

	def _start_gift_event(self) -> None:
		"""Start the gift event with falling gift particles and snow"""
		self.gift_event_active = True
		self.gift_event_start_time = time.time()
		self.gift_event_duration = 120.0  # 120 seconds as requested
		self.gift_event_total_money = 0.0  # Reset total money tracking
		self.gift_particles.clear()

		# Initialize gift event snowflakes (separate from regular snow)
		self.gift_snowflake_particles = []
		flake_count = 80  # More snowflakes for gift event atmosphere
		for _ in range(flake_count):
			self.gift_snowflake_particles.append((
				random.uniform(0, self.screen_w),  # Random x position
				random.uniform(-100, 0),  # Start above screen
				random.uniform(0.8, 1.8)  # Medium speed for gift atmosphere
			))

		# Start jingle sound if available
		if self.jingle_sound:
			try:
				self.jingle_sound.play(-1)  # Loop jingle during gift event
				print("[Sound] Started gift jingle")
			except Exception as e:
				print(f"[Sound] Failed to start jingle: {e}")

	def _stop_gift_event(self) -> None:
		"""Stop the gift event and show summary"""
		if self.gift_event_active:
			self.gift_event_active = False
			self.gift_particles.clear()

			# Stop jingle sound
			if self.jingle_sound:
				try:
					self.jingle_sound.stop()
					print("[Sound] Stopped gift jingle")
				except Exception as e:
					pass

			# Show summary text for 5 seconds
			self.gift_event_summary_text = FloatingText(
				f"Gift Event Complete! Earned ${self.gift_event_total_money:.1f}",
				(self.screen_w // 2 - 200, self.screen_h // 2),
				(255, 215, 0),  # Gold color
				5.0  # 5 seconds as requested
			)
			self.floating_texts.append(self.gift_event_summary_text)

	# ---------- Rebirth ----------
	def rebirth_cost(self) -> float:
		return self.rebirth_cost_base * (self.rebirth_cost_growth ** self.rebirth_count)

	# ---------- Weather ----------
	def _start_rain(self) -> None:
		self.rain_active = True
		self.rain_start_time = time.time()
		self.rain_duration = random.uniform(50.0, 70.0)  # 50-70 seconds (around 60 seconds)
		self.rain_intensity = random.uniform(0.4, 0.9)  # 40-90% intensity (higher range)
		self.rain_drops.clear()

		# Initialize more rain drops for better visibility
		drop_count = int(80 * self.rain_intensity)  # More drops
		for _ in range(drop_count):
			self.rain_drops.append((
				random.uniform(0, self.screen_w),
				random.uniform(-100, 0),
				random.uniform(3, 8)  # Faster drops
			))

		# Start rain sound
		self._start_rain_sound()

	def _start_snow(self) -> None:
		self.snow_active = True
		self.snow_start_time = time.time()
		self.snowflake_particles.clear()

		# Initialize snowflakes
		flake_count = 120  # More snowflakes for better visibility
		for _ in range(flake_count):
			self.snowflake_particles.append((
				random.uniform(0, self.screen_w),
				random.uniform(-100, 0),
				random.uniform(0.5, 1.5)  # Slower speed for snow
			))

		# Start snow sound
		self._start_snow_sound()

	def _update_weather(self, dt: float) -> None:
		# Update tick timer
		self.time_since_last_tick += dt

		# Check if a tick has occurred (every 60 seconds)
		if self.time_since_last_tick >= self.tick_interval:
			self.time_since_last_tick = 0.0  # Reset tick timer

			# Only roll for events if no events are currently active (all events are mutually exclusive)
			if not self.rain_active and not self.snow_active and not self.gift_event_active:
				rand = random.random()
				if rand < self.rain_chance_per_tick:
					self._start_rain()
				elif rand < self.rain_chance_per_tick + self.snow_chance_per_tick:
					self._start_snow()
				elif rand < self.rain_chance_per_tick + self.snow_chance_per_tick + self.gift_chance_per_tick:
					self._start_gift_event()

		# Update active weather events
		if self.rain_active:
			# Update rain duration
			if time.time() - self.rain_start_time > self.rain_duration:
				self.rain_active = False
				self.rain_drops.clear()
				self._stop_rain_sound()
				return

			# Update rain drops
			for i in range(len(self.rain_drops) - 1, -1, -1):
				x, y, speed = self.rain_drops[i]
				y += speed * dt * 60  # Move down

				if y > self.screen_h:
					# Reset drop to top
					self.rain_drops[i] = (random.uniform(0, self.screen_w), -10, speed)
				else:
					self.rain_drops[i] = (x, y, speed)

			# Add new drops occasionally
			if random.random() < self.rain_intensity * 0.15:  # More frequent new drops
				self.rain_drops.append((
					random.uniform(0, self.screen_w),
					-10,
					random.uniform(3, 8)
				))

		if self.snow_active:
			# Update snow duration (30 seconds)
			if time.time() - self.snow_start_time > 30.0:
				self.snow_active = False
				self.snowflake_particles.clear()
				self._stop_snow_sound()
				return

			# Update snowflakes
			for i in range(len(self.snowflake_particles) - 1, -1, -1):
				x, y, speed = self.snowflake_particles[i]
				y += speed * dt * 60  # Move down slowly

				if y > self.screen_h:
					# Reset flake to top
					self.snowflake_particles[i] = (random.uniform(0, self.screen_w), -10, speed)
				else:
					self.snowflake_particles[i] = (x, y, speed)

		# Update gift event snowflakes
		if self.gift_event_active and hasattr(self, 'gift_snowflake_particles'):
			# Update snowflakes during gift event
			for i in range(len(self.gift_snowflake_particles) - 1, -1, -1):
				x, y, speed = self.gift_snowflake_particles[i]
				y += speed * dt * 60  # Fall down slowly like snow

				if y > self.screen_h:
					# Reset flake to top
					self.gift_snowflake_particles[i] = (random.uniform(0, self.screen_w), -10, speed)
				else:
					self.gift_snowflake_particles[i] = (x, y, speed)

		# Update gift event
		if self.gift_event_active:
			# Update gift event duration
			if time.time() - self.gift_event_start_time > self.gift_event_duration:
				self._stop_gift_event()
				return

			# Update gift particles
			for i in range(len(self.gift_particles) - 1, -1, -1):
				x, y, speed, gift_type = self.gift_particles[i]
				y += speed * dt * 60  # Fall down

				if y > self.screen_h:
					# Gift reached bottom - collect money and remove
					# Base gift value (like residents give income, gifts give this base amount)
					base_gift_value = random.uniform(5.0, 15.0)

					# Apply same multipliers as income (house, upgrades, rebirth, etc.)
					house_mult = 1 + (self.house_level - 1) * 0.25
					upgrade_mult = (self.upgrade_mult_per_level ** self.upgrade_level) if self.upgrade_level else 1.0
					income_boost_mult = (1.25 ** self.income_boost_level) if self.income_boost_level else 1.0  # Shop upgrade
					rebirth_mult = (self.rebirth_mult_per ** self.rebirth_count) if self.rebirth_count else 1.0

					# Calculate final gift value with multipliers
					money_value = base_gift_value * house_mult * upgrade_mult * income_boost_mult * rebirth_mult

					self.money += money_value
					self.gift_event_total_money += money_value  # Track total

					# Add floating text for gift money
					text_pos = (x, self.screen_h - 50)
					money_text = f"+${money_value:.1f}"
					self.floating_texts.append(FloatingText(money_text, text_pos, (255, 215, 0), 2.0, 0))  # Gold color, no vertical movement
					self.gift_particles.pop(i)
				else:
					self.gift_particles[i] = (x, y, speed, gift_type)

			# Create new gift particles during event (falling consistently)
			if random.random() < 0.015:  # 1.5% chance per frame to spawn
				gift_type = random.choice([0, 1])  # 0 for gift.jpg, 1 for gift2.jpg
				self.gift_particles.append((
					random.uniform(0, self.screen_w),  # Random x position
					-10,  # Start above screen
					random.uniform(1.5, 3.0),  # Falling speed
					gift_type
				))

	def _draw_rain(self, screen: pygame.Surface) -> None:
		if not self.rain_active:
			return

		# Draw rain drops - make them more visible
		for x, y, speed in self.rain_drops:
			# Rain drop is a thicker, more visible line
			end_y = y + 20  # Longer drops
			# Use a brighter color and thicker line
			pygame.draw.line(screen, (150, 180, 220), (x, y), (x, end_y), 2)

		# Rain overlay - much darker
		overlay = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
		# Much darker overlay: 60-120 alpha instead of 20
		overlay_alpha = int(60 + (40 * self.rain_intensity))
		overlay.fill((0, 0, 0, overlay_alpha))
		screen.blit(overlay, (0, 0))

	def _draw_snow(self, screen: pygame.Surface) -> None:
		if not self.snow_active:
			return

		# Draw snowflakes as small white circles
		for x, y, speed in self.snowflake_particles:
			pygame.draw.circle(screen, (255, 255, 255), (int(x), int(y)), 2)

		# Snow overlay - lighter blue tint
		overlay = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
		overlay.fill((200, 220, 240, 30))  # Light blue tint for snow
		screen.blit(overlay, (0, 0))

	def _draw_gifts(self, screen: pygame.Surface) -> None:
		if not self.gift_event_active:
			return

		# Draw falling gift sprites using scaled images
		for x, y, speed, gift_type in self.gift_particles:
			# Use scaled gift sprites for proper sizing
			if gift_type == 0 and self.gift_icon_scaled:
				gift_img = self.gift_icon_scaled
			elif gift_type == 1 and self.gift2_icon_scaled:
				gift_img = self.gift2_icon_scaled
			else:
				continue  # Skip if scaled sprite not available

			# Draw the gift image at the particle position
			screen.blit(gift_img, (int(x), int(y)))

	# ---------- Scaling ----------
	def _scale_background_cover(self) -> None:
		# Aspect-fill (cover): no borders, may crop edges
		bw, bh = self.background_base.get_size()
		sw, sh = self.screen_w, self.screen_h
		scale = max(sw / bw, sh / bh)
		new_size = (max(1, int(bw * scale)), max(1, int(bh * scale)))
		self.background = pygame.transform.smoothscale(self.background_base, new_size)
		self.bg_pos = ((sw - new_size[0]) // 2, (sh - new_size[1]) // 2)

	def _target_house_size(self) -> int:
		# Make the house size responsive, aiming for ~65% of screen height
		size = int(self.screen_h * 0.65)
		return max(64, size)  # Set a reasonable minimum size

	def _scale_house_assets(self, initial: bool) -> None:
		# Scale house assets to the target size
		new_size = self._target_house_size()
		target_size = (new_size, new_size)

		# Scale all available house images
		for i in range(len(self.house_images_base)):
			self.house_images_scaled[i] = pygame.transform.smoothscale(self.house_images_base[i], target_size)

		self.house_size = new_size

		# Set the current house image based on house level (change every 10 levels)
		current_house_idx = min((self.house_level - 1) // 10, len(self.house_images_scaled) - 1)
		if self.house_images_scaled[current_house_idx]:
			self.house_img = self.house_images_scaled[current_house_idx]

		if initial:
			# Initialize house in center of screen
			house_x = (self.screen_w - new_size) // 2
			house_y = (self.screen_h - new_size) // 2
			self.house_rect = pygame.Rect(house_x, house_y, new_size, new_size)
		else:
			# Update house position on resize to stay centered
			if self.house_rect:
				house_x = (self.screen_w - new_size) // 2
				house_y = (self.screen_h - new_size) // 2
				self.house_rect = pygame.Rect(house_x, house_y, new_size, new_size)

	def _scale_gift_assets(self, initial: bool) -> None:
		"""Scale gift sprites for the gift event"""
		# Scale gift sprites to a fixed small size for particle effects
		gift_size = (32, 32)  # Small size appropriate for falling particles

		if self.gift_icon:
			self.gift_icon_scaled = pygame.transform.smoothscale(self.gift_icon, gift_size)
		if self.gift2_icon:
			self.gift2_icon_scaled = pygame.transform.smoothscale(self.gift2_icon, gift_size)

	# ---------- Layout ----------
	def _rebuild_layout(self) -> None:
		pad = 10
		self.btn_hire_resident = pygame.Rect(pad, self.topbar_h + 8, 170, 44)
		self.btn_house_upgrade = pygame.Rect(pad + 180, self.topbar_h + 8, 170, 44)
		self.btn_rebirth = pygame.Rect(pad + 360, self.topbar_h + 8, 220, 44)
		self.btn_menu = pygame.Rect(self.screen_w - 120, 6, 110, 36)

		self.btn_click = pygame.Rect(self.screen_w - 190, self.topbar_h + 8, 180, 70)
		self.btn_click_upgrade = pygame.Rect(self.screen_w - 190, self.topbar_h + 88, 180, 44)

		# Shop button (update position for current screen size)
		self.btn_shop = pygame.Rect(self.screen_w - 200, self.screen_h - 80, 180, 60)

		# Menu modal
		mw, mh = 420, 300
		self.menu_rect = pygame.Rect((self.screen_w - mw) // 2, (self.screen_h - mh) // 2, mw, mh)
		btn_w, btn_h = 160, 44
		self.menu_btn_save = pygame.Rect(self.menu_rect.x + 20, self.menu_rect.y + 70, btn_w, btn_h)
		self.menu_btn_save_quit = pygame.Rect(self.menu_rect.x + 20 + btn_w + 20, self.menu_rect.y + 70, btn_w, btn_h)
		self.menu_btn_quit = pygame.Rect(self.menu_rect.x + 20, self.menu_rect.y + 130, btn_w, btn_h)
		self.menu_btn_reset = pygame.Rect(self.menu_rect.x + 20 + btn_w + 20, self.menu_rect.y + 130, btn_w, btn_h)
		self.menu_btn_close = pygame.Rect(self.menu_rect.x + mw - 28 - 8, self.menu_rect.y + 8, 28, 28)

		# Confirm modal
		cw, ch = 420, 200
		self.confirm_rect = pygame.Rect((self.screen_w - cw) // 2, (self.screen_h - ch) // 2, cw, ch)
		self.confirm_btn_yes = pygame.Rect(self.confirm_rect.x + 60, self.confirm_rect.y + ch - 60, 120, 40)
		self.confirm_btn_no = pygame.Rect(self.confirm_rect.x + cw - 60 - 120, self.confirm_rect.y + ch - 60, 120, 40)

	def on_resize(self, new_size: Tuple[int, int]) -> None:
		self.prev_screen_w, self.prev_screen_h = self.screen_w, self.screen_h
		self.screen_w, self.screen_h = new_size
		self._rebuild_layout()
		self._scale_background_cover()
		self._scale_house_assets(initial=False)

	# ---------- Input ----------
	def handle_event(self, event: pygame.event.Event) -> None:
		if event.type == pygame.KEYDOWN:
			if event.key == pygame.K_ESCAPE:
				self.menu_open = not self.menu_open
				self.confirm_reset_open = False
			elif event.key == pygame.K_s:
				self.save_game()
			elif event.key == pygame.K_l:
				self.load_game()
			return

		if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
			pos = event.pos

			# Menu interactions
			if self.menu_open:
				if self.confirm_reset_open:
					if self.confirm_btn_yes.collidepoint(pos):
						self._do_full_reset()
						self.confirm_reset_open = False
						self.menu_open = False
						return
					if self.confirm_btn_no.collidepoint(pos):
						self.confirm_reset_open = False
						return
					return
				if self.menu_btn_close.collidepoint(pos):
					self.menu_open = False
					return
				if self.menu_btn_save.collidepoint(pos):
					self.save_game()
					return
				if self.menu_btn_save_quit.collidepoint(pos):
					self.save_game()
					pygame.event.post(pygame.event.Event(pygame.QUIT))
					return
				if self.menu_btn_quit.collidepoint(pos):
					pygame.event.post(pygame.event.Event(pygame.QUIT))
					return
				if self.menu_btn_reset.collidepoint(pos):
					self.confirm_reset_open = True
					return
				return

			# Topbar menu
			if self.btn_menu.collidepoint(pos):
				self.menu_open = True
				self.confirm_reset_open = False
				return

			# Game clicks
			if self.btn_hire_resident.collidepoint(pos):
				self._hire_resident()
				return
			if self.btn_house_upgrade.collidepoint(pos):
				if self.money >= self.house_upgrade_cost:
					self._upgrade_house()
				return
			if self.btn_rebirth.collidepoint(pos):
				cost = self.rebirth_cost()
				if self.money >= cost:
					self.money -= cost
					self.rebirth_count += 1
					# Reset house level and related upgrades
					self.house_level = 1
					self.house_upgrade_cost = 100.0
					self.upgrade_level = 0
					self.upgrade_cost = 50.0
					self.click_level = 0
					self.click_upgrade_cost = 20.0
					self.residents = 0
					self.resident_cost = 15.0
					# Reset house image to basic on rebirth
					if self.house_images_scaled[0]:
						self.house_img = self.house_images_scaled[0]
					# Reset shop upgrades on rebirth
					for item in self.shop_items:
						item.level = 0
					self.click_power_level = 0
					self.income_boost_level = 0
				return

			if self.btn_click.collidepoint(pos):
				self._do_click_earn()
				return
			if self.btn_click_upgrade.collidepoint(pos):
				if self.money >= self.click_upgrade_cost:
					self.money -= self.click_upgrade_cost
					self.click_level += 1
					self.click_upgrade_cost *= self.click_upgrade_growth
				return

			# Shop button
			if self.btn_shop.collidepoint(pos):
				self.shop_open = not self.shop_open
				return

			# Shop interactions (only if shop is open)
			if self.shop_open:
				# Handle buy buttons
				for i, item in enumerate(self.shop_items):
					btn_rect = pygame.Rect(500, 120 + i * 100, 120, 40)  # Buy button position
					if btn_rect.collidepoint(pos) and self.money >= item.get_cost():
						self.money -= item.get_cost()
						item.level += 1
						# Update relevant variables based on item type
						if item.effect_type == "click_power":
							self.click_power_level = item.level
						elif item.effect_type == "income_boost":
							self.income_boost_level = item.level
						return
				# Close button (bottom-center of shop menu)
				close_button_rect = pygame.Rect(self.screen_w // 2 - 60, self.screen_h - 100, 120, 40)
				if close_button_rect.collidepoint(pos):
					self.shop_open = False
					return

			# If no buttons were clicked, do general click to earn
			self._do_click_earn()

	# ---------- Logic ----------
	def _hire_resident(self) -> None:
		if self.money >= self.resident_cost:
			self.money -= self.resident_cost
			self.residents += 1
			self.resident_cost *= self.resident_cost_growth

	def _upgrade_house(self) -> None:
		if self.money >= self.house_upgrade_cost:
			self.money -= self.house_upgrade_cost
			self.house_level += 1
			self.house_upgrade_cost *= self.house_upgrade_growth

			# Update house image based on new level (change every 10 levels)
			current_house_idx = min((self.house_level - 1) // 10, len(self.house_images_scaled) - 1)
			if self.house_images_scaled[current_house_idx]:
				self.house_img = self.house_images_scaled[current_house_idx]

	def _do_click_earn(self) -> None:
		click_mult = (self.click_mult_per_level ** self.click_level) if self.click_level else 1.0
		click_power_mult = (1.5 ** self.click_power_level) if self.click_power_level else 1.0  # Shop upgrade
		rebirth_mult = (self.rebirth_mult_per ** self.rebirth_count) if self.rebirth_count else 1.0

		earned = self.click_base * click_mult * click_power_mult * rebirth_mult
		self.money += earned

		# Add click animation at mouse position
		mouse_pos = pygame.mouse.get_pos()
		self.click_animations.append(ClickAnimation(mouse_pos))

		# Add floating text showing earned amount
		earned_text = f"+${earned:.2f}"
		color = (0, 255, 0) if earned >= 10 else (255, 255, 0) if earned >= 1 else (255, 255, 255)
		self.floating_texts.append(FloatingText(earned_text, mouse_pos, color))

	def _do_autoclick(self, position: Tuple[float, float]) -> None:
		"""Simulate an autoclick at the given position (usually house center)"""
		click_mult = (self.click_mult_per_level ** self.click_level) if self.click_level else 1.0
		click_power_mult = (1.5 ** self.click_power_level) if self.click_power_level else 1.0  # Shop upgrade
		rebirth_mult = (self.rebirth_mult_per ** self.rebirth_count) if self.rebirth_count else 1.0

		earned = self.click_base * click_mult * click_power_mult * rebirth_mult
		self.money += earned

		# Add click animation at autoclick position
		self.click_animations.append(ClickAnimation(position))

		# Add smaller floating text for autoclicks
		earned_text = f"+${earned:.1f}"
		color = (150, 150, 255)  # Blue to distinguish from manual clicks
		self.floating_texts.append(FloatingText(earned_text, position, color))

	def update(self, dt: float) -> None:
		# Start background music if not already playing
		if not self.music_playing:
			self._start_background_music()

		# Update weather
		self._update_weather(dt)

		# --- Income Calculation ---
		# Base income from residents
		base_income = self.residents * self.income_per_resident

		# House level acts as a multiplier
		house_mult = 1 + (self.house_level - 1) * 0.25

		# Other multipliers
		upgrade_mult = (self.upgrade_mult_per_level ** self.upgrade_level) if self.upgrade_level else 1.0
		income_boost_mult = (1.25 ** self.income_boost_level) if self.income_boost_level else 1.0  # Shop upgrade
		rebirth_mult = (self.rebirth_mult_per ** self.rebirth_count) if self.rebirth_count else 1.0

		# Weather effects on income
		weather_mult = 1.0
		if self.rain_active:
			weather_mult = 1.0 - (self.rain_intensity * 0.7)  # 30-70% reduction
		elif self.snow_active:
			weather_mult = 0.0  # Snow freezes all income

		total_income = base_income * house_mult * upgrade_mult * income_boost_mult * rebirth_mult * weather_mult
		self.money += total_income * dt

		# --- Autoclicker ---
		if self.shop_items[0].level > 0:  # Autoclicker level > 0
			# Weather effects on autoclicker
			weather_mult = 1.0
			if self.rain_active:
				weather_mult = 1.0 - (self.rain_intensity * 0.7)  # 30-70% slowdown (same as income)
			elif self.snow_active:
				weather_mult = 0.0  # Complete freeze during snow

			if weather_mult > 0:  # Only run if not completely frozen
				self.autoclicker_timer += dt
				base_interval = self.autoclicker_interval / (1 + self.shop_items[0].level * 0.5)  # Faster with levels
				current_interval = base_interval / weather_mult  # Weather affects speed
				if self.autoclicker_timer >= current_interval:
					self.autoclicker_timer = 0.0
					# Simulate a click in the center of the house
					house_center = self.house_rect.center
					self._do_autoclick(house_center)

		# --- Animations ---
		# Update floating text
		for i in range(len(self.floating_texts) - 1, -1, -1):
			if self.floating_texts[i].update(dt):
				self.floating_texts.pop(i)

		# Update click animations
		for i in range(len(self.click_animations) - 1, -1, -1):
			if self.click_animations[i].update(dt):
				self.click_animations.pop(i)

		# --- Animation ---
		self.house_animation_timer += dt

	# ---------- Draw ----------
	def draw(self, screen: pygame.Surface) -> None:
		# Background
		screen.blit(self.background, self.bg_pos)

		# Main house
		if self.house_rect:
			# Breathing animation
			scale_factor = 1.0 + 0.01 * abs(pygame.math.Vector2(1, 0).rotate(self.house_animation_timer * 120).y)
			scaled_size = int(self.house_size * scale_factor)
			scaled_img = pygame.transform.smoothscale(self.house_img, (scaled_size, scaled_size))
			scaled_rect = scaled_img.get_rect(center=self.house_rect.center)

			# Draw the house
			screen.blit(scaled_img, scaled_rect)
			# Remove the gray border around the house

		# Rain effect
		self._draw_rain(screen)

		# Snow effect
		self._draw_snow(screen)

		# Gift event snow effect
		if self.gift_event_active and hasattr(self, 'gift_snowflake_particles'):
			# Draw gift event snowflakes
			for x, y, speed in self.gift_snowflake_particles:
				pygame.draw.circle(screen, (255, 255, 255), (int(x), int(y)), 3)  # Slightly larger snowflakes

		# Gift event effect
		self._draw_gifts(screen)

		# Top bar
		pygame.draw.rect(screen, (25, 25, 25), (0, 0, self.screen_w, self.topbar_h))
		upgrade_mult = (self.upgrade_mult_per_level ** self.upgrade_level) if self.upgrade_level else 1.0
		rebirth_mult = (self.rebirth_mult_per ** self.rebirth_count) if self.rebirth_count else 1.0
		click_mult = (self.click_mult_per_level ** self.click_level) if self.click_level else 1.0

		screen.blit(self.money_icon, (12, 10))
		
		# Weather status
		weather_text = ""
		if self.rain_active:
			weather_text = f"  🌧️ Rain (-{int(self.rain_intensity * 70)}%)"
		elif self.snow_active:
			weather_text = f"  ❄️ Snow (Frozen)"
		elif self.gift_event_active:
			weather_text = f"  🎁 Gifts!"
		
		house_mult = 1 + (self.house_level - 1) * 0.5
		total_mult = house_mult * upgrade_mult * rebirth_mult
		txt = (
			f"${self.money:,.0f} | Residents: {self.residents} | House Lvl: {self.house_level} | "
			f"Multiplier: {total_mult:.2f}x"
		)
		screen.blit(self.font.render(txt, True, (240, 240, 240)), (12 + 28 + 8, 12))

		# Buttons
		self._draw_button(screen, self.btn_hire_resident, f"Hire Resident (${self.resident_cost:,.0f})")
		self._draw_button(screen, self.btn_house_upgrade, f"Upgrade House (${self.house_upgrade_cost:,.0f})")
		self._draw_button(screen, self.btn_rebirth, f"Rebirth (${self.rebirth_cost():,.0f})", icon=self.rebirth_icon)
		self._draw_button(screen, self.btn_menu, "Menu")

		# Clicker UI
		self._draw_big_button(
			screen,
			self.btn_click,
			"CLICK +",
			f"+{(self.click_base*click_mult*rebirth_mult):.2f} per click",
		)
		self._draw_button(
			screen,
			self.btn_click_upgrade,
			f"Click Upgrade (${self.click_upgrade_cost:,.0f})",
		)

		# Shop button
		self._draw_button(screen, self.btn_shop, "Shop")

		# Draw animations (floating text and click animations)
		for animation in self.click_animations:
			animation.draw(screen)
		for text in self.floating_texts:
			text.draw(screen, self.small_font)

		# Overlays
		if self.menu_open:
			self._draw_menu(screen)
			if self.confirm_reset_open:
				self._draw_confirm(screen)
		if self.shop_open:
			self._draw_shop(screen)

	# ---------- UI helpers ----------
	def _draw_button(self, screen: pygame.Surface, rect: pygame.Rect, label: str, icon: pygame.Surface | None = None, highlighted: bool = False) -> None:
		mouse_over = rect.collidepoint(pygame.mouse.get_pos())
		bg = (95, 120, 95) if highlighted else ((80, 80, 80) if mouse_over else (70, 70, 70))
		pygame.draw.rect(screen, bg, rect, border_radius=6)
		pygame.draw.rect(screen, (30, 30, 30), rect, 2, border_radius=6)

		if icon is not None:
			icon_rect = icon.get_rect()
			icon_rect.centery = rect.centery
			icon_rect.x = rect.x + 10
			screen.blit(icon, icon_rect)
			text_pos_x = icon_rect.right + 8
		else:
			text_pos_x = rect.centerx

		text = self.small_font.render(label, True, (240, 240, 240))
		if icon is not None:
			screen.blit(text, (text_pos_x, rect.y + (rect.height - text.get_height()) // 2))
		else:
			screen.blit(text, text.get_rect(center=rect.center))

	def _draw_big_button(self, screen: pygame.Surface, rect: pygame.Rect, title: str, subtitle: str) -> None:
		mouse_over = rect.collidepoint(pygame.mouse.get_pos())
		pygame.draw.rect(screen, (100, 90, 70) if mouse_over else (90, 80, 60), rect, border_radius=8)
		pygame.draw.rect(screen, (40, 40, 40), rect, 2, border_radius=8)
		title_surf = self.font.render(title, True, (255, 240, 200))
		sub_surf = self.small_font.render(subtitle, True, (255, 245, 220))
		screen.blit(title_surf, (rect.x + 12, rect.y + 8))
		screen.blit(sub_surf, (rect.x + 12, rect.y + 36))

	def _draw_menu(self, screen: pygame.Surface) -> None:
		dim = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
		dim.fill((0, 0, 0, 120))
		screen.blit(dim, (0, 0))

		pygame.draw.rect(screen, (235, 235, 235), self.menu_rect, border_radius=10)
		pygame.draw.rect(screen, (50, 50, 50), self.menu_rect, 2, border_radius=10)
		title = self.big_font.render("Menu", True, (20, 20, 20))
		screen.blit(title, (self.menu_rect.x + 20, self.menu_rect.y + 20))
		author = self.small_font.render("Developed by Giuseppe Lo Savio", True, (100, 100, 100))
		screen.blit(author, (self.menu_rect.x + 20, self.menu_rect.y + 45))
		self._draw_button(screen, self.menu_btn_close, "X")
		self._draw_button(screen, self.menu_btn_save, "Save")
		self._draw_button(screen, self.menu_btn_save_quit, "Save & Quit")
		self._draw_button(screen, self.menu_btn_quit, "Quit")
		self._draw_button(screen, self.menu_btn_reset, "Reset Save")

	def _draw_confirm(self, screen: pygame.Surface) -> None:
		pygame.draw.rect(screen, (245, 240, 240), self.confirm_rect, border_radius=10)
		pygame.draw.rect(screen, (120, 60, 60), self.confirm_rect, 2, border_radius=10)
		msg1 = self.big_font.render("Reset and delete your save?", True, (40, 20, 20))
		msg2 = self.small_font.render("This cannot be undone.", True, (80, 40, 40))
		screen.blit(msg1, (self.confirm_rect.x + 20, self.confirm_rect.y + 20))
		screen.blit(msg2, (self.confirm_rect.x + 20, self.confirm_rect.y + 60))
		self._draw_button(screen, self.confirm_btn_yes, "Yes")
		self._draw_button(screen, self.confirm_btn_no, "No")

	def _draw_shop(self, screen: pygame.Surface) -> None:
		dim = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
		dim.fill((0, 0, 0, 150))
		screen.blit(dim, (0, 0))

		# Shop panel background
		shop_rect = pygame.Rect(20, 60, self.screen_w - 40, self.screen_h - 140)
		pygame.draw.rect(screen, (235, 235, 235), shop_rect, border_radius=10)
		pygame.draw.rect(screen, (50, 50, 50), shop_rect, 2, border_radius=10)

		# Shop title
		title = self.big_font.render("Shop", True, (20, 20, 20))
		screen.blit(title, (40, 80))

		# Close button (bottom of shop menu)
		close_button_rect = pygame.Rect(self.screen_w // 2 - 60, self.screen_h - 100, 120, 40)
		pygame.draw.rect(screen, (200, 50, 50), close_button_rect, border_radius=6)
		pygame.draw.rect(screen, (30, 30, 30), close_button_rect, 2, border_radius=6)
		close_text = self.small_font.render("Close", True, (240, 240, 240))
		screen.blit(close_text, (self.screen_w // 2 - 25, self.screen_h - 90))

		# Draw shop items
		for i, item in enumerate(self.shop_items):
			y_offset = 120 + i * 100

			# Item icon
			icon_rect = pygame.Rect(40, y_offset, 48, 48)
			pygame.draw.rect(screen, (220, 220, 220), icon_rect, border_radius=6)
			screen.blit(item.image, (44, y_offset + 4))

			# Item details
			name_text = self.font.render(item.name, True, (20, 20, 20))
			screen.blit(name_text, (100, y_offset))

			cost_text = self.small_font.render(f"Cost: ${item.get_cost():,.0f}", True, (100, 100, 100))
			screen.blit(cost_text, (100, y_offset + 25))

			level_text = self.small_font.render(f"Level: {item.level}", True, (100, 100, 100))
			screen.blit(level_text, (250, y_offset + 25))

			# Description (multiline if needed)
			desc_text = self.small_font.render(item.description, True, (80, 80, 80))
			screen.blit(desc_text, (100, y_offset + 40))

			# Buy button
			btn_rect = pygame.Rect(500, y_offset, 120, 40)
			can_afford = item.can_afford(self.money)
			btn_color = (80, 150, 80) if can_afford else (150, 80, 80)
			pygame.draw.rect(screen, btn_color, btn_rect, border_radius=6)
			pygame.draw.rect(screen, (30, 30, 30), btn_rect, 2, border_radius=6)

			btn_text_color = (240, 240, 240) if can_afford else (200, 200, 200)
			btn_text = self.small_font.render("Buy", True, btn_text_color)
			screen.blit(btn_text, (540, y_offset + 10))

		# Shop stats in bottom-right
		stats_rect = pygame.Rect(self.screen_w - 220, self.screen_h - 100, 200, 80)
		pygame.draw.rect(screen, (255, 255, 255), stats_rect, border_radius=8)
		pygame.draw.rect(screen, (50, 50, 50), stats_rect, 2, border_radius=8)

		stats_title = self.small_font.render("Shop Upgrades", True, (20, 20, 20))
		screen.blit(stats_title, (self.screen_w - 210, self.screen_h - 85))

		if self.shop_items[0].level > 0:  # Autoclicker
			autoclick_speed = 1.0 / (self.autoclicker_interval / (1 + self.shop_items[0].level * 0.5))
			autoclick_text = f"Autoclicker: {autoclick_speed:.1f}/s"
			screen.blit(self.small_font.render(autoclick_text, True, (20, 20, 20)), (self.screen_w - 210, self.screen_h - 70))

		click_power_text = f"Click Power: {self.click_power_level}"
		screen.blit(self.small_font.render(click_power_text, True, (20, 20, 20)), (self.screen_w - 210, self.screen_h - 55))

		income_boost_text = f"Income Boost: {self.income_boost_level}"
		screen.blit(self.small_font.render(income_boost_text, True, (20, 20, 20)), (self.screen_w - 210, self.screen_h - 40))

	# ---------- Save/Load / Reset ----------
	def serialize(self) -> dict:
		return {
			"screen": [self.screen_w, self.screen_h],
			"money": self.money,
			"house_level": self.house_level,
			"house_upgrade_cost": self.house_upgrade_cost,
			"residents": self.residents,
			"resident_cost": self.resident_cost,
			"topbar_h": self.topbar_h,
			"upgrade_level": self.upgrade_level,
			"upgrade_cost": self.upgrade_cost,
			"upgrade_growth": self.upgrade_growth,
			"upgrade_mult_per_level": self.upgrade_mult_per_level,
			"rebirth_count": self.rebirth_count,
			"rebirth_mult_per": self.rebirth_mult_per,
			"rebirth_cost_base": self.rebirth_cost_base,
			"rebirth_cost_growth": self.rebirth_cost_growth,
			"click_base": self.click_base,
			"click_level": self.click_level,
			"click_mult_per_level": self.click_mult_per_level,
			"click_upgrade_cost": self.click_upgrade_cost,
			"click_upgrade_growth": self.click_upgrade_growth,
			# Shop data
			"autoclicker_level": self.shop_items[0].level if self.shop_items else 0,
			"click_power_level": self.click_power_level,
			"income_boost_level": self.income_boost_level,
		}

	def deserialize(self, data: dict) -> None:
		self.money = float(data.get("money", 0.0))
		self.house_level = int(data.get("house_level", 1))
		self.house_upgrade_cost = float(data.get("house_upgrade_cost", 100.0))
		self.residents = int(data.get("residents", 0))
		self.resident_cost = float(data.get("resident_cost", 15.0))
		self.topbar_h = int(data.get("topbar_h", 48))

		self.upgrade_level = int(data.get("upgrade_level", 0))
		self.upgrade_cost = float(data.get("upgrade_cost", 50.0))
		self.upgrade_growth = float(data.get("upgrade_growth", 1.5))
		self.upgrade_mult_per_level = float(data.get("upgrade_mult_per_level", 1.2))

		self.rebirth_count = int(data.get("rebirth_count", 0))
		self.rebirth_mult_per = float(data.get("rebirth_mult_per", 1.05))
		self.rebirth_cost_base = float(data.get("rebirth_cost_base", 50_000.0))
		self.rebirth_cost_growth = float(data.get("rebirth_cost_growth", 2.0))

		self.click_base = float(data.get("click_base", 1.0))
		self.click_level = int(data.get("click_level", 0))
		self.click_mult_per_level = float(data.get("click_mult_per_level", 1.25))
		self.click_upgrade_cost = float(data.get("click_upgrade_cost", 20.0))
		self.click_upgrade_growth = float(data.get("click_upgrade_growth", 1.6))

		# Load shop data
		autoclicker_level = int(data.get("autoclicker_level", 0))
		if self.shop_items and len(self.shop_items) > 0:
			self.shop_items[0].level = autoclicker_level
		self.click_power_level = int(data.get("click_power_level", 0))
		self.income_boost_level = int(data.get("income_boost_level", 0))

		# Update shop item levels if they match
		for item in self.shop_items:
			if item.effect_type == "click_power":
				item.level = self.click_power_level
			elif item.effect_type == "income_boost":
				item.level = self.income_boost_level

		self._scale_background_cover()
		self._scale_house_assets(initial=True)

	def save_game(self) -> None:
		try:
			save_state(self.serialize())
			print("[Save] Game saved.")
		except Exception as e:
			print(f"[Save] Failed: {e}")

	def load_game(self) -> None:
		try:
			data = load_state()
			if data:
				self.deserialize(data)
				print("[Save] Game loaded.")
			else:
				print("[Save] No save found.")
		except Exception as e:
			print(f"[Save] Failed to load: {e}")

	def _do_full_reset(self) -> None:
		try:
			delete_save()
		except Exception:
			pass
		self.money = 50.0
		self.house_level = 1
		self.house_upgrade_cost = 100.0
		self.residents = 0
		self.resident_cost = 15.0

		self.upgrade_level = 0
		self.upgrade_cost = 50.0
		self.upgrade_growth = 1.5
		self.upgrade_mult_per_level = 1.2

		self.rebirth_count = 0
		self.rebirth_mult_per = 1.05
		self.rebirth_cost_base = 50_000.0
		self.rebirth_cost_growth = 2.0

		self.click_base = 1.0
		self.click_level = 0
		self.click_mult_per_level = 1.25
		self.click_upgrade_cost = 20.0
		self.click_upgrade_growth = 1.6

		# Reset shop upgrades
		for item in self.shop_items:
			item.level = 0
		self.click_power_level = 0
		self.income_boost_level = 0

		self._scale_background_cover()
		self._scale_house_assets(initial=True)
