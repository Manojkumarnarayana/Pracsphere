# Setup

## Requirements
- Chrome or Edge (recent Chromium with EyeDropper API).
- Optional: Node.js (for `scripts/test_color_utils.js`), Python 3 + Pillow (for `scripts/generate_icons.py`).

## Load unpacked
1. Open `chrome://extensions` (or `edge://extensions`).
2. Enable Developer mode.
3. Load unpacked -> select `D:\pracspherev3\othermisctools\chromeAddons\PracColorPicker`.
4. Pin PracColorPicker to the toolbar. Shortcut: `Alt+Shift+P` (change at `chrome://extensions/shortcuts`).

No `npm install`, no build, no environment variables, no ports.

## Regenerate icons
```powershell
pip install Pillow   # once, if missing
python scripts/generate_icons.py
```
Writes `icons/icon16|32|48|128.png` and `icons/logo.png`.
