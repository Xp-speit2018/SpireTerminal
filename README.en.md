<h1 align="center">Spire Terminal</h1>

<p align="center"><strong>Play Slay the Spire 2 in your terminal. Build the deck, pick the route, and review each fight before committing.</strong></p>

<p align="center">
  <a href="https://github.com/Xp-speit2018/SpireTerminal/releases/latest"><img alt="Release v0.1.4" src="https://img.shields.io/badge/release-v0.1.4-91dfb8?style=flat-square"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-85bafa?style=flat-square">
  <img alt="Slay the Spire 2 v0.115.0" src="https://img.shields.io/badge/STS2-v0.115.0-ffcb81?style=flat-square">
  <a href="https://textual.textualize.io/"><img alt="Python 3.11 and Textual" src="https://img.shields.io/badge/Python_3.11-Textual-b9a1ed?style=flat-square"></a>
</p>

<p align="center"><a href="README.md">简体中文</a>　/　<b>English</b></p>

![Ironclad run through a rest site, rewards, a potion event, the shop and the Queen fight](docs/assets/queen-eng.gif)

*Floor 49. The Ironclad takes down the Queen in seven turns, losing just 1 HP. Burning Blood brings him back to full health. Final score: 5,478.*

## Quick start

You need **Windows x64** and a local **Steam installation of Slay the Spire 2 v0.115.0**. Windows Terminal is recommended. Python and the combat solver are bundled.

1. Download `SpireTerminal-win-x64.zip` from [Releases](https://github.com/Xp-speit2018/SpireTerminal/releases/latest). Extract it to a writable folder, keep `_internal` beside the executable, and run `SpireTerminal.exe`.
2. Open **设置** (Settings) and choose English, 简体中文 or 繁體中文. The interface and game text switch together.
3. Start a new run as the Ironclad at A0 and unlock characters and Ascensions as you play. To experiment with an unlocked profile, choose the free-play slot.

Already playing on Steam? Open the save slot menu and import one of the three local profiles. The terminal copies your unlocks and active solo run into a separate slot. It never writes back to the original.

## From route selection to the score screen

- **Map and deck** — Review prior acts and inspect changes to HP, gold and cards on each floor. Remove, upgrade or transform cards directly in your deck. Ineligible cards stay in place and dim.
- **Combat** — Watch the best plan update as the solver searches. Compare HP lost, healing and potion use, then freeze a plan. Only **Execute** plays the cards. The battle report attributes actual healing to its sources. Tune the search budget and potion and relic policies in Settings. A time-limited search may miss the optimal line.
- **Events and rewards** — Hover or focus an option to see details. Enable predictions to preview supported event outcomes. Recommendations highlight choices without moving keyboard focus.

## Mouse, keyboard and commands

![Choosing Headbutt and taking route 1 with the mouse, arrow keys and typed commands](docs/assets/controls-eng.gif)

| Goal | Mouse | Keyboard | Type and press Enter |
| --- | --- | --- | --- |
| Pick Headbutt from group 3 | Hover to inspect, click to take | ↓ ↓ Enter | `3.2` |
| Take route 1 | Click the question mark on the map | → ← to compare routes, then Enter | `1` |

In the opening demo, `232` reveals an area at row 2, column 3 of the Crystal Sphere. The last digit selects a single tile (`1`) or an area (`2`). In the shop, press ↓ ↓ → from the top-left slot, then Enter to buy the Blood Potion for 38 gold.

### Shortcuts

| Action | Keys |
| --- | --- |
| Navigate and confirm | Arrow keys, then `Enter` |
| Switch between choices, potions, deck, relics and map | `Tab` / `Shift+Tab` or `Shift` + arrow keys |
| Compare a card with its upgrade | `Enter` while inspecting the deck |
| Review other acts | `PgUp` / `PgDn` while inspecting the map |
| Choose by number | Type `3.2` and press `Enter` to take the second card from reward group 3 |
| Browse available commands | Type `/`, select with ↑ ↓, complete with `Tab`, run with `Enter`, return to navigation with `Esc` |

Try `/menu`, `/settings` or `/sl`. When a checkpoint is available, `/sl` restores the latest autosave.

## Optional SpireNet plugin

Download `SpireNet-win-x64.zip` from the [v0.1.3 release](https://github.com/Xp-speit2018/SpireTerminal/releases/tag/v0.1.3). Extract it as shown below, restart the terminal and enable recommendations in Settings. The combat solver works without the plugin.

```text
SpireTerminal.exe
_internal/
SpireNet/
├── manifest.json
└── …
```

The six character models run locally on CPU using ONNX and quantized weights. No GPU or PyTorch installation is required. The percentage beside a choice estimates how likely the model is to pick it. The header estimates the chance of winning the run. Multiple card rewards are evaluated independently, so those recommendations are approximate.

## Updates and troubleshooting

- **Upgrading** — Finish any older run without a room snapshot in its original version. Close the terminal and back up the folder. Extract the new version separately, then copy over `terminal-saves/`, `phone115*.json` and the optional `SpireNet/` folder.
- **Game not found** — Check the game version or set `STS2_RUNTIME` to the game's `data_sts2_windows_x86_64` directory. First launch reads local game text and generates descriptions per language under `%LOCALAPPDATA%\SpireTerminal\resources`.
- **Verification and diagnostics** — Check downloads against `SHA256SUMS.txt` on the release page. Run `Diagnostics.cmd` to create a local diagnostics archive. Review it for personal data before sharing.

## Under the hood

Textual renders the interface. SpireHost drives the locally installed game engine. CombatSolver searches combat sequences, Random Foreseer previews event outcomes, and SpireNet recommends choices outside combat. See the [build guide in Chinese](docs/DEVELOPMENT.md).

This unofficial fan project is unaffiliated with Mega Crit. Slay the Spire 2 and its content belong to Mega Crit.

[CombatSolver](https://github.com/Torch1230/CombatSolver) · [Random Foreseer](https://github.com/hotwords123/StS2.RandomForeseer) · [RitsuLib](https://github.com/BAKAOLC/STS2-RitsuLib) · [SpireNet](https://github.com/YuuLuo/spirenet) · [SpireAdvisor](https://github.com/YuuLuo/spire-advisor) · [Textual](https://github.com/Textualize/textual)

[Third-party notices](notices/README.txt) · [Solver attribution](solver/THIRD_PARTY_NOTICES.md)
