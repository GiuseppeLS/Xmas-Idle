## Xmas-Idle(Pygame)



A minimal idle city builder prototype. Place houses to earn passive income, buy upgrades to multiply income, and use rebirths to gain a permanent income multiplier.



### Requirements

- Python 3.9+
- See `requirements.txt`



### Installation & Run

#### Option 1: Run from Source
Needs Python 3.9+ and dependencies installed.

```bash
pip install -r requirements.txt
python main.py
```

#### Option 2: Download Windows Executable
Download the latest `XmasIdleHouse.exe` from the [Releases](https://github.com/GiuseppeLS/Xmas-Idle/releases) section.

Simply double-click the `.exe` file to play - no installation required!



### Controls

- Click "Buy House" then click on the map to place a house (if you can afford it).
- Click "Upgrade" to increase the global income multiplier; cost scales exponentially.
- Click "Rebirth" to reset progress and gain a permanent rebirth multiplier.



### Assets

The game loads from these paths (relative to project root):

- `Citybuilder/Images/Entity/House.jpg`
- `Citybuilder/Images/Background/Background.jpg`
- `Citybuilder/Images/Buttons/Upgrade.jpg`
- `Citybuilder/Images/Buttons/Rebirth.jpg`
- `Citybuilder/Images/Visuals/Money.jpg`



Missing assets will be replaced by colored placeholders so the game still runs.



### Structure

- `main.py` – entry point
- `citybuilder/game_manager.py` – core loop and state
- `citybuilder/asset_loader.py` – resilient image loading
- `citybuilder/house.py` – house entity & placement
- `citybuilder/upgrade.py` – upgrade system
- `citybuilder/rebirth.py` – rebirth system
- `citybuilder/ui.py` – UI & buttons
