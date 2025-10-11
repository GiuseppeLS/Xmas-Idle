import os, json
from typing import Any, Dict

def get_save_dir() -> str:
	base = os.path.expanduser("~")
	save_dir = os.path.join(base, ".citybuilder_saves")
	os.makedirs(save_dir, exist_ok=True)
	return save_dir

def get_save_path(name: str = "save.json") -> str:
	return os.path.join(get_save_dir(), name)

def save_state(state: Dict[str, Any], path: str | None = None) -> None:
	path = path or get_save_path()
	tmp_path = path + ".tmp"
	with open(tmp_path, "w", encoding="utf-8") as f:
		json.dump(state, f, ensure_ascii=False, separators=(",", ":"), indent=0)
	os.replace(tmp_path, path)

def load_state(path: str | None = None) -> Dict[str, Any] | None:
	path = path or get_save_path()
	if not os.path.exists(path):
		return None
	try:
		with open(path, "r", encoding="utf-8") as f:
			return json.load(f)
	except Exception:
		return None

def delete_save(path: str | None = None) -> None:
	path = path or get_save_path()
	try:
		if os.path.exists(path):
			os.remove(path)
	except Exception:
		pass