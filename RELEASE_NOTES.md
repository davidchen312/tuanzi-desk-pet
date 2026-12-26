## Tuanzi Desk Pet v2.8.12 — English Edition

This branch (`en-2.8.12`) is the full English localization of v2.8.12. Every menu, setting, button, bubble line, skin name and lore entry, journal prompt, workshop label, diagnostic report, and AI persona prompt is in English. Existing Chinese saves are migrated automatically on load via `en_strings.migrate_state()`.

### v2.8.12 upstream fixes included
- **Material gloss no longer lands on the face**: `material_gloss_image()` now paints only a very faint top-edge sheen instead of a blurred white oval over the face (which appeared as a grey-white patch on dark skins). Velvet has no gloss at all.
- **Material Feel selector**: Settings → Material Feel (Auto / Velvet / Porcelain / Jelly / Glass / Metal), applied instantly and saved with the profile; petting reactions follow the chosen material.
- **Original eye catchlights preserved**: `assets/cat.png` is untouched; the dead `_draw_gaze_eyes()` code was removed.
- **Regression check**: `face_gloss_checks()` verifies that no glossy material creates a bright patch in the center of the face on a black background.

### Also included from v2.8.11 and earlier
- Four skin features (weather skins, zone dyeing, material feel, collection milestones) and four companion features (relationship graph, desk duty roster, business trips, group photos & custom nicknames).
- Dual-platform Workshop with share codes, `.tzsave` cross-device archive import/export, Feature Catalog, one-click Diagnostics, Journal, companion chatter, 175 skins with origin lore, three persona tint levels, hidden Developer Mode, and four system modes with real feature trimming.

### Validation
- `pet_mac.py --selftest`, English-edition coverage checks, `py_compile`, and workflow validation all pass on the English branch (`--uitest` requires a macOS GUI session).
- macOS arm64 and x64 assets remain available on `main`.
