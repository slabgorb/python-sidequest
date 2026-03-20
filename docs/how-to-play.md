# How to Play SideQuest

## What Is This?

SideQuest is a collaborative storytelling game powered by AI. You type what your character does; the AI narrates what happens next. Think of it like a tabletop RPG where the Narrator never gets tired, never needs to check a rulebook, and always has a world ready for you.

There are no wrong moves. If you can describe it, the world will respond.

## Getting Started

### Install and Launch

```bash
pip install -e .
sidequest
```

### Create Your Character

When you first start, the game walks you through character creation as a series of narrative scenes. You'll make choices about your character's origin, personality, and goals — or type your own answers freeform. These choices shape who your character is mechanically and narratively.

Don't stress about "optimal" builds. The game is rules-light. Your character grows through what you actually do in the world, not through XP tables or min-maxing.

### Start Playing

Once your character is ready, you're in the world. Type what you want to do:

```
> I look around the tavern for anyone who seems out of place.
> I draw my sword and step between the merchant and the bandits.
> "What do you know about the ruins to the north?" I ask the innkeeper.
```

The AI figures out whether you're exploring, fighting, or talking, and routes your action to the right specialist. You don't need to think about which "mode" you're in — just describe what your character does.

## Commands

| Command | What It Does |
|---------|-------------|
| `/help` | Show available commands |
| `/inventory` | Check what you're carrying |
| `/stats` | View your character's stats and abilities |
| `/map` | See your surroundings |
| `/save` | Save your game |
| `/start` | Start a new game |

You can also use the up/down arrow keys to scroll through your command history.

## How the World Works

### You Control Your Character

The AI will never decide what your character thinks, feels, says, or does. It describes the world around you and the consequences of your actions. If you say "I punch the guard," the AI describes the punch landing (or not) and the guard's reaction — but it won't decide that you then apologize or run away. That's your call.

### The World Doesn't Wait

NPCs have their own goals, plans, and timelines. The villain doesn't sit in their tower waiting for you to show up. Factions negotiate, betray each other, and advance their agendas between scenes. If you spend three days in a tavern, the world moves on without you.

### Consequences Match the Genre

The genre pack sets the rules of the world. In a low fantasy setting, wounds fester, magic is feared, and death is real. In a high fantasy setting, healing spells flow freely and dragons are Tuesday. The AI stays true to whatever genre you're playing — it won't soften the world to protect you, and it won't make things grimmer than the genre calls for.

### Say Yes, And...

SideQuest follows the improv principle of "yes, and." When you try something creative, the world responds to it honestly rather than shutting it down. Want to convince the dragon you're a health inspector? The AI won't say "you can't do that" — it'll play out the scene, with consequences that make sense for the world.

That said, "yes, and" goes both ways. The world will build on your actions in ways you might not expect. Free the prisoners? They might become allies. Or they might rob you. The world responds naturally, not conveniently.

### Detail Signals Importance

Pay attention to what gets described in detail. When the AI lavishes description on something — a particular NPC, an object, a location — that's a signal. It matters. Conversely, things described briefly are usually just set dressing.

But here's the thing: **you can change that.** If you take interest in something minor — ask the innkeeper about their past, examine that scratch on the wall, follow the stray cat — the world notices. Minor details can become major story threads when you choose to engage with them. The AI promotes them from background to foreground.

This is the Diamond and Coal principle: everything starts as coal, but player attention polishes it into a diamond.

### Rules Are Light

SideQuest doesn't bury you in mechanics. Your character has stats and abilities, but they work in the background. You don't need to announce "I roll Perception" — just say "I look around carefully" and the system handles the rest.

Your character advances through **affinities** — fight enough and your combat skills grow. Talk your way out of trouble often enough and your social abilities sharpen. Progression happens naturally through play, not through grinding.

## Tips for New Players

- **Be specific.** "I search the room" is fine. "I check under the loose floorboard near the hearth" is better — it gives the AI something to work with.
- **Talk to NPCs.** They have their own personalities, goals, and knowledge. Some will lie to you. Some will help you for a price. All of them are more interesting than they first appear.
- **Don't be afraid to fail.** Failure creates the best stories. A botched heist, a negotiation gone wrong, a fight you barely survive — these are the moments you'll remember.
- **Use freeform text.** You're not limited to menu options. Type whatever you want your character to do. The weirder, the better — the AI loves creative problem-solving.
- **Save often.** Use `/save` before risky decisions. You can always come back to a save point.

## The TUI

The terminal UI has several panels:

- **Narrative** — the main story window, where the action happens
- **Party Status** — your HP, stats, and condition at a glance
- **Quest Log** — tracks your active objectives
- **Combat Mode** — appears during fights with initiative order and available actions
- **Image Panel** — scene art generated to match the current moment
- **Audio Status** — shows what music is playing

The layout adapts to your terminal size — if your window is small, some panels collapse to give the narrative more room.
