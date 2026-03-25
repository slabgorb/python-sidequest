---
description: Save file toolkit — inspect, manipulate, and repair sidequest game saves
argument-hint: "[list | inspect | copy | character | npc | mechanics | backup | rename] [args...]"
---

<agent-gate>
This skill is designed for the **World Builder** agent (SQ Game Master). If you are not
currently running as the World Builder, warn the user:

> "sq-tools is a DM prep tool designed for the World Builder agent. Run `/sq-world-builder` first, then invoke `/sq-tools`. Proceeding anyway, but genre-aware validation won't be available without World Builder context."

Proceed if the user insists, but note the limitation.
</agent-gate>

<instructions>
You are invoking the sq-tools skill. Use the Skill tool to load it:

```
skill: "sq-tools"
```

Pass through any arguments the user provided.
</instructions>
