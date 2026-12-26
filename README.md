# Tuanzi Desk Pet · English Edition (macOS)

<img src="assets/icon_1024.png" alt="Tuanzi" width="140" align="right">

A cozy cat desktop pet living on your Mac. Tuanzi gets hungry, sleepy and lonely, wanders around your screen, and loves being fed, petted, played with and talked to. It also supports AI chat, counseling, a local workshop, cross-device saves, persona companions, and 175 skins.

This is the **English edition** on branch `en-2.8.12`, based on **Tuanzi Desk Pet v2.8.12**. All UI labels, menus, dialogue lines, skin names and lore, journal prompts, and diagnostics are in English. Internal identifiers and save keys stay compatible, and `en_strings.py` automatically migrates an existing Chinese save when it is loaded.

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

## Quick start

```sh
pip install pillow PyQt6 certifi
python3 pet_mac.py
```

| Command | What it does |
| --- | --- |
| `python3 pet_mac.py` | Start normally |
| `python3 pet_mac.py --reset` | Reset fullness (keeps companion archive) |
| `python3 pet_mac.py --quiet` | Start silently |
| `python3 pet_mac.py --selftest` | Logic / render self-check (no window) |
| `python3 pet_mac.py --uitest` | UI self-check (screenshots then quits) |

Build a signed `.app` / `.dmg`: `bash build_mac.sh`.

## Highlights

- **Cute interactions**: click to bounce, hold to pet, drag around multi-monitor desktops, feed dried fish, play, water reminders, focus timer, night nap, and idle animations.
- **175 skins + Codex**: 175 fur colors with unlock conditions, rarity and lore, weather skins, zone dyeing, material feel (Velvet / Porcelain / Jelly / Glass / Metal), and collection milestones.
- **Companions & personas**: summon multiple companions with separate saves, 17 persona masks with weather × mood reactions, relationship graph, desk duty roster, visits, group photos and custom nicknames.
- **Workshop**: persona cards, custom skins, skits and share codes (`TZ2:P:` / `TZ2:S:` / `TZ2:K:` / `TZ2:Z:`).
- **Journal & memory**: daily journal, monthly postcard, encounter anniversary, sticky notes and remembered conversations.
- **AI chat**: DeepSeek / OpenAI-compatible providers, local Ollama, web search, study / social / counseling / full-permission modes.
- **Cross-device saves**: export / import `.tzsave` archives (AI keys excluded by default), one-click diagnostics, and a searchable Feature Catalog.
- **System modes**: Child / Youth / Mental-health / Senior modes genuinely trim features; hidden Developer Mode unlocks everything.

## Controls

- **Left click**: bounce; **hold 0.5s**: pet; **drag**: move
- **Right click / menu bar paw**: full menu
- **Settings**: skins, name, schedule, water, AI, visits, walk, click-through, eco mode, tint level, material feel, archives & diagnostics, Developer Mode

## Data & privacy

Everything lives locally in `~/Library/Application Support/DeskCatPet/`. No network traffic except features you explicitly enable (online AI chat, visits); local Ollama mode is fully offline.

## License

Apache License 2.0 © 2026 Tuanzi Desk Pet Authors — see `LICENSE`.
