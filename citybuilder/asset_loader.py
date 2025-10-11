import os
import sys
import pygame
from typing import Optional, Tuple

class AssetLoader:
	"""
	Loads images from Citybuilder/Images/... using absolute paths based on:
	- _MEIPASS when running from a PyInstaller bundle (exe)
	- the project root (parent of this 'citybuilder' package) when running from source
	Falls back to a colored placeholder and prints a console warning if the file is missing.
	"""

	def __init__(self) -> None:
		base_dir = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
		self.project_root = base_dir
		self.cache: dict[str, pygame.Surface] = {}
		# House mappings - updated to match actual file names
		house_mappings = {
			"house": os.path.join("Citybuilder", "Images", "Entity", "House.jpg"),
			"house2": os.path.join("Citybuilder", "Images", "Entity", "House2.jpg"),
			"house3": os.path.join("Citybuilder", "Images", "Entity", "House3.png"),
			"house4": os.path.join("Citybuilder", "Images", "Entity", "House4.png"),
			"house5": os.path.join("Citybuilder", "Images", "Entity", "House5.png"),
		}

		self.mapping = {
			**house_mappings,
			"house_upgrade": os.path.join("Citybuilder", "Images", "Entity", "House_upgrade.jpg"),
			"background": os.path.join("Citybuilder", "Images", "Background", "Background.jpg"),
			"upgrade": os.path.join("Citybuilder", "Images", "Buttons", "Upgrade.jpg"),
			"rebirth": os.path.join("Citybuilder", "Images", "Buttons", "Rebirth.jpg"),
			"cursor": os.path.join("Citybuilder", "Images", "Buttons", "cursor.jpg"),
			"gift": os.path.join("Citybuilder", "Images", "Visuals", "gift.jpg"),
			"gift2": os.path.join("Citybuilder", "Images", "Visuals", "gift2.jpg"),
			"money": os.path.join("Citybuilder", "Images", "Visuals", "Money.jpg"),
		}

	def _abs(self, rel: str) -> str:
		return os.path.join(self.project_root, rel)

	def load(
		self,
		key: str,
		size: Optional[Tuple[int, int]] = None,
		placeholder_color: Tuple[int, int, int] = (200, 60, 60),
	) -> pygame.Surface:
		cache_key = f"{key}:{size}"
		if cache_key in self.cache:
			return self.cache[cache_key]

		path = self._abs(self.mapping[key])
		if os.path.exists(path):
			try:
				surf = pygame.image.load(path).convert_alpha()
				if size:
					surf = pygame.transform.smoothscale(surf, size)
			except Exception as e:
				print(f"[AssetLoader] Failed to load '{path}': {e}")
				surf = self._placeholder(size, placeholder_color)
		else:
			print(f"[AssetLoader] Missing file -> {path}")
			surf = self._placeholder(size, placeholder_color)

		self.cache[cache_key] = surf
		return surf

	def _placeholder(self, size: Optional[Tuple[int, int]], color: Tuple[int, int, int]) -> pygame.Surface:
		placeholder_size = size or (64, 64)
		surf = pygame.Surface(placeholder_size, pygame.SRCALPHA)
		surf.fill(color)
		return surf
