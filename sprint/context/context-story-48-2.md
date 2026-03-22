---
parent: 48-context.md
workflow: tdd
---
# Story 48-2: macOS PyInstaller build

## Business Context

Keith runs the server on his M3 Max and also plays as a participant. While he can run the client directly from a dev venv, a bundled macOS app is cleaner for actual play sessions — no terminal, no venv activation, no risk of accidentally running a stale version. It also validates that the PyInstaller pipeline works on the platform where the game is developed, before the CI pipeline is the only source of truth.

This story is lower risk than 48-1 (same Python, same PyInstaller, native platform with no platform-substitution concerns like mlx→faster-whisper).

## Technical Guardrails

- **Create:** `sidequest/client/sidequest-client-macos.spec` — PyInstaller spec file for macOS Apple Silicon.
  - Entry point: `sidequest/client/cli.py`
  - Include: PySide6 hooks, QtWebEngineProcess, `mlx_whisper` and its Metal dependencies
  - Mode: `--onedir` producing a `.app` bundle
  - Target: `arm64` (Apple Silicon)
  - Code signing: ad-hoc (`codesign --deep --sign -`) for local use — avoids Gatekeeper on Keith's own machine

- **Create:** `.github/workflows/build-client-macos.yml` — GitHub Actions workflow.
  - Trigger: push to `main`, manual dispatch
  - Runner: `macos-latest` (Apple Silicon)
  - Steps: checkout, setup Python 3.11, install dependencies, run PyInstaller, zip `.app`, upload artifact as `SideQuest-macos-arm64.zip`

- **Do NOT modify:** `whisper_transcriber.py` for macOS — `mlx_whisper` is the correct backend and is already implemented. Verify it is included in the bundle.

- **Pattern:** Follow the same spec file structure as 48-1 (Windows). The two specs should differ only in platform-specific paths and the Windows/macOS DLL inclusion logic.

## Scope Boundaries

**In scope:**
- macOS `.spec` file producing a `.app` bundle
- GitHub Actions macOS workflow
- Ad-hoc code signing for local launch
- Verified: `.app` launches on M3 Mac, QWebEngineView renders, mlx-whisper available in bundle
- `pyproject.toml` already has `dist` extra from 48-1 — no new deps needed

**Out of scope:**
- Notarization and App Store distribution (future — requires Apple Developer account)
- Intel macOS support (no current need)
- Universal binary (arm64 only for now)
- Windows-specific concerns (48-1)

## AC Context

1. **Artifact produced by CI:** The GitHub Actions macOS workflow completes and uploads `SideQuest-macos-arm64.zip` as a build artifact.

2. **Launches on M3 Mac:** The `.app` bundle launches without Gatekeeper blocking it (ad-hoc signing applied). No "app is damaged" error.

3. **Connect screen renders:** QWebEngineView-based narrative panel loads and renders HTML. Connect screen is visible.

4. **mlx-whisper available:** `mlx_whisper` is importable from within the bundle. The `WhisperTranscriber` can be instantiated without an ImportError.

5. **Platform factory correct:** `create_transcriber()` on macOS returns a `WhisperTranscriber` (mlx-backed), not the `faster-whisper` Windows variant.

6. **No regression to dev venv:** Running `sidequest` from the dev venv (non-bundled) still works. The `.spec` file and CI workflow do not modify the installed package.

## Assumptions

- `mlx_whisper` and its Metal dependencies are handled by PyInstaller's hidden imports mechanism or a manual `hiddenimports` entry in the spec file.
- QWebEngineView on macOS requires the same `QtWebEngineProcess` inclusion as Windows — handled by `pyinstaller-hooks-contrib`.
- The `macos-latest` GitHub Actions runner is Apple Silicon (M-series) as of 2026. If it is still Intel, the `arm64` target may need an explicit cross-compile flag or a self-hosted runner.
