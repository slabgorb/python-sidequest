# 8-14

## Problem

Problem: When players moved from one scene to the next, the game's image panel stayed blank — AI-generated scene artwork was being computed but never actually displayed in the terminal window. Why it matters: Visual scene imagery is a core part of the immersive experience; a dungeon master game that can't show its pictures is like a pop-up book with blank pages.

---

## What Changed

Think of the game's image system like a restaurant kitchen with a broken pass-through window. The chef (the AI image renderer) was cooking beautiful dishes, but no one was opening the window to deliver them to the table.

This story opened that window. Now when the AI generates a scene image, it gets handed directly to the image panel in the game screen. A "loading" message appears while the image is being painted so players know something is happening. The panel itself was also made taller so images have room to breathe.

As part of the same batch of work, character creation got two quality-of-life improvements: a "Scene X of Y" counter so players know how far along they are, and a "Previous" button so they can go back and change an earlier choice without starting over.

---

## Why This Approach

The image renderer and the game's user interface run on different "tracks" — the renderer uses one event loop, the TUI uses another. Trying to pass images between them through the original shared queue caused silent failures (nothing crashed, nothing displayed).

The fix was to take a direct route: after the AI responds to a player command, the app interprets any scene cues itself and renders images right there in the TUI's own event loop. No cross-track handoff, no dropped packages. A dedicated message type (`RenderResultReady`) carries the finished image to the panel, and a loading indicator keeps players informed while they wait.

---
