# 19-7

## Problem

**Problem:** The application's logging system was fragmented, inconsistent, and leaking test noise into production files. **Why it matters:** When something goes wrong in a live game session, the team needs clean, reliable logs to diagnose the issue quickly. Messy logs waste debugging time and erode confidence in observability data.

---

## What Changed

Imagine a building's intercom system where every department jury-rigged their own speaker into the main wire — some labeled "front desk," some labeled nothing at all, and some were left on even during fire drills. This change replaced that with a single, properly wired intercom panel.

Specifically:

- **One place now controls all logging** — a new `logging_config.py` file is the single source of truth for how logs are formatted and where they go.
- **Every module now identifies itself** — log lines now show exactly which part of the codebase generated them (e.g., `[sidequest.orchestrator]`) instead of anonymous or mislabeled entries.
- **Duplicate speaker problem fixed** — restarting the app used to accidentally attach a second logging handler, causing every message to print twice. A guard now prevents that.
- **Tests no longer dirty the production log** — running the test suite used to write junk entries into the real `discord.log` file. Tests now get their own isolated setup that skips file output entirely.

---

## Why This Approach

The fix follows a standard "single responsibility" principle: one module owns logging setup, and everyone else just asks for a logger by their own name. The `testing=True` flag on the setup function is a lightweight switch that keeps production behavior unchanged while giving tests a clean sandbox. This approach is idempotent — calling setup twice does nothing harmful — which is exactly the kind of defensive design that prevents subtle restart bugs.

---
