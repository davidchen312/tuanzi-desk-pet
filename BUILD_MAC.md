# Tuanzi Desk Pet · English Edition (macOS) — Build Guide

This branch is the **English edition of Tuanzi Desk Pet v2.8.12**. The macOS app bundle is
named `Tuanzi Desk Pet.app`, and the packaged installer is `Tuanzi Desk Pet.dmg`.

## Why builds must run on macOS

Apple bundle tools (`codesign`, `notarytool`, `iconutil`) only exist on macOS, and the
original Windows client relies on Win32 APIs. The macOS build chain consists of:

- `pet_mac.py` — macOS app (PIL rendering + PyQt6 transparent window)
- `pet_extra.py` — shared pet logic and self-checks
- `en_strings.py` — English localization map plus Chinese-save migration
- `build_mac.sh` — builds the `.icns` icon, bundles `.app` with PyInstaller, signs, and creates `.dmg`
- `.github/workflows/build-macos.yml` — cloud Mac builds via GitHub Actions

## A. Build locally on a Mac (fastest)

```bash
cd tuanzi-desk-pet
python3 pet_mac.py --selftest
bash build_mac.sh
```

Outputs:

- `dist/Tuanzi Desk Pet.app`
- `dist/Tuanzi Desk Pet.dmg`

By default the bundle is **ad-hoc signed**: free, no developer account needed, and it runs
on your own Mac. If Gatekeeper blocks the first launch, right-click the app → **Open**, or run:

```bash
xattr -dr com.apple.quarantine "/Applications/Tuanzi Desk Pet.app"
```

## B. Developer ID signing + notarization

With an Apple Developer account ($99/year), the app opens without warnings on any Mac:

```bash
xcrun notarytool store-credentials "deskcat" \
  --apple-id "YOUR_APPLE_ID" \
  --team-id "YOUR_TEAM_ID" \
  --password "APP_SPECIFIC_PASSWORD"

SIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)" \
NOTARY_PROFILE=deskcat \
bash build_mac.sh
```

The script signs from the inside out (dylibs → Frameworks → executable → bundle), submits
for notarization, staples the ticket, and verifies the result (usually 1–5 minutes).

## C. Cloud build without a Mac

Push this branch to GitHub, then open **Actions → Build & Release macOS App → Run workflow**.
Artifacts appear as `TuanziPet-macOS-<version>-<arch>.dmg` and `-app.zip` for both arm64 and x64.

## Notes specific to the English edition

- All user-facing UI, dialogue, AI system prompts, feature catalog, and all 175 skin lore
  entries are in English.
- Loading an existing Chinese save automatically migrates known enum values (skin, mood,
  mode, material, tint level) via `en_strings.migrate_state()`. Free-form user text is kept.
- The `check_parity.py` step against the Chinese Windows repository is intentionally omitted
  on this branch because `pet_extra.py` is localized here.
