# How to Play SideQuest

## What Is This?

SideQuest is a collaborative storytelling game powered by AI. You type what your character does; the AI narrates what happens next. Think of it like a tabletop RPG where the Narrator never gets tired, never needs to check a rulebook, and always has a world ready for you.

There are no wrong moves. If you can describe it, the world will respond.

## Getting Started

### Install and Launch

```bash
pip install .
sidequest
```

By default, SideQuest launches in the Low Fantasy genre — a gritty world where steel matters more than spells. To play a different genre:

```bash
sidequest --genre mutant_wasteland
sidequest --genre elemental_harmony
```

See [Genre Packs](#genre-packs) below for what's available.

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

## The Contract

You and the AI are building a story together. You control your character — what they do, say, think, and feel. The AI controls everything else: the world, the NPCs, the weather, the consequences.

This means:

- **You will never be told what your character does.** The AI describes the world's response to your actions. It will never narrate your character speaking, acting, thinking, or feeling without your input.
- **The world will surprise you.** NPCs have their own agendas. Plans go sideways. Consequences ripple outward in ways you didn't predict. This is a feature, not a bug.
- **There are no wrong answers.** The game responds to whatever you type. There's no "correct" approach to any situation.

## How Actions Work

Type what your character does in natural language. The system figures out the rest.

**Exploring:**
```
> I examine the door for traps before opening it.
> I climb the cliff face, looking for handholds.
> I follow the blood trail into the forest.
```

**Fighting:**
```
> I swing my sword at the bandit's legs to trip him.
> I throw the lantern at the oil puddle.
> I grab the chandelier and swing across the room.
```

**Talking:**
```
> "I'm looking for the woman who was here last night. Red cloak, scar on her left hand."
> I try to convince the guard that I'm an inspector.
> I lie and say the duke sent me.
```

You don't need to specify a skill check, announce a roll, or declare a mode. Just describe the action and the AI handles the mechanics behind the scenes.

## The Living World

### NPCs Are People

Every character you meet has their own motivations:

- **They have goals** — the merchant wants to profit, the guard wants to go home, the villain wants power. They act on these goals whether you're watching or not.
- **They can say no** — not every NPC will help you, sell to you, or answer your questions. Some will lie. Some will try to manipulate you.
- **They remember** — help someone and they'll remember. Betray someone and they'll remember that too. Factions share information.
- **They can die** — NPCs aren't immortal. In a dangerous world, people die. Important characters included.

### Time Passes

The world doesn't freeze when you rest. If you spend three days recovering at an inn:

- The bandits you were tracking may have moved on
- The merchant caravan may have already left
- The villain's plan may have advanced a step
- Factions may have negotiated, fought, or shifted alliances

This creates urgency — not artificial time pressure, but the natural sense that the world is bigger than your character and it doesn't revolve around you.

### Consequences Are Real

The genre pack sets the tone, and the AI stays true to it:

- **In a low fantasy world** — wounds get infected, food runs out, magic terrifies people, and death is permanent. A fight with three armed guards is a serious problem.
- **In a high fantasy world** — healing magic is available, monsters are expected, and heroes perform extraordinary feats. A fight with three guards is Tuesday.

The AI won't soften consequences to protect you, and it won't make things grimmer than the genre calls for. Whatever the rules of the world are, they apply consistently.

## Diamond and Coal

This is one of SideQuest's core design principles, and understanding it makes the game richer.

**Detail signals importance.** When the AI describes something at length — an NPC's expression, the scratches on a door, the way the wind changes direction — it's telling you something matters. When it describes something briefly, it's set dressing.

**But you can change that.**

Everything in the world starts as coal — background detail. When you choose to engage with it, you can polish it into a diamond:

- Ask the innkeeper about their past → they become a character with a story
- Examine the scratch marks on the wall → they become a clue
- Follow the stray cat → it leads somewhere interesting

The AI tracks what you pay attention to. Minor characters get promoted. Background details become plot points. The story follows your curiosity.

The reverse is also true — if the AI puts a lot of detail into something and you ignore it, the world notes your indifference and moves on. The opportunity may pass. That NPC with the urgent message may find someone else to tell.

## Playing Creatively

### Yes, And...

SideQuest follows the improv principle. When you try something creative, the world engages with it honestly:

- Want to bluff your way past the guards by pretending to be a health inspector? The AI plays the scene.
- Want to negotiate with the dragon instead of fighting it? The dragon has its own personality and might listen — or might not.
- Want to start a tavern brawl as a distraction? The AI simulates the chaos.

"Yes, and" doesn't mean "yes, it works." It means "yes, the world responds to your attempt." The outcome depends on the situation, your character's abilities, and sometimes luck.

### Be Specific

The more specific your action, the more the AI has to work with:

| Generic | Specific |
|---------|----------|
| "I search the room" | "I check under the mattress and behind the painting" |
| "I attack" | "I feint left and thrust at his sword arm" |
| "I talk to the guard" | "I offer the guard a drink and ask what he knows about last night's commotion" |

Specific actions get richer responses and better outcomes.

### Failure Is Interesting

Some of the best stories come from things going wrong:

- The heist that goes sideways creates more story than the one that goes perfectly
- The negotiation you botch reveals something about the NPC you wouldn't have learned otherwise
- The fight you barely survive is more memorable than the one you won easily

Don't reload saves just because something went wrong. Let the consequences play out. The story is better for it.

## Rules-Light Philosophy

SideQuest keeps mechanics in the background:

- **Stats exist** but you rarely need to think about them. Your character's abilities influence outcomes, but you don't need to do math.
- **Progression is natural.** Your character's affinities grow through what you actually do, not through XP grinding. Fight often and your combat affinity rises. Persuade often and your social skills sharpen. Each genre pack defines its own set of affinities that fit the world.
- **No dice rolling.** The AI considers your character's stats, the situation, and the genre's rules to determine outcomes. You just play.
- **Inventory is sensible.** You have a carry limit, but the game doesn't make you count arrows. Important items get attention; mundane gear is assumed.

## Commands

| Command | What It Does |
|---------|-------------|
| `/party` | View your character sheet |
| `/save` | Open the save/load screen |
| `/load` | Open the save/load screen |
| `/image` | View the current scene image in an overlay |

You can also use the up/down arrow keys to scroll through your command history.

## Genre Packs

Genre packs completely change the game's setting, tone, rules, and feel. Switch genres and you're in a different world — same engine, entirely different experience.

### Low Fantasy (default)

**Launch:** `sidequest` or `sidequest --genre low_fantasy`

A gritty, mud-and-blood world where steel matters more than spells. Inspired by sword-and-sorcery fiction — magic is rare, feared, and never flashy. Set in the Shattered Reach, a fractured land of petty lordships, merchant conspiracies, and religious inquisitors hunting hedge witches. Wounds fester. Food runs out. Trust is the scarcest currency.

### Mutant Wasteland

**Launch:** `sidequest --genre mutant_wasteland`

Post-apocalyptic mutant adventure. The world ended, and what came after is stranger than what came before. Scavenge ancient technology, survive the irradiated wastes, discover what the Ancients left behind. Mutations are as common as freckles. Technology is either treasure or trap. Whether gods exist is less interesting than whether the reactor under the mountain still works.

### Elemental Harmony

**Launch:** `sidequest --genre elemental_harmony`

Elemental martial arts in a world inspired by historical Asia — Tokugawa-era Japan, Imperial China, Joseon Korea, Khmer kingdoms, Vedic India, Polynesian seafarers. Channelers shape fire, earth, water, and air through disciplined forms. The spirit world is close, connected, and has opinions. Character growth comes through training, discipline, and spiritual breakthroughs.

---

Want to create your own genre pack? See [Genre Packs](genre-packs.md) for the full format and a step-by-step guide.

## The TUI

The terminal UI has several panels:

- **Narrative** — the main story window, where the action happens
- **Party Status** — your HP, stats, and condition at a glance
- **Quest Log** — tracks your active objectives
- **Combat Mode** — appears during fights with initiative order and available actions
- **Image Panel** — scene art generated to match the current moment
- **Audio Status** — shows what music is playing (music plays automatically based on the scene mood)

The layout adapts to your terminal size — if your window is small, some panels collapse to give the narrative more room.

## Playing via Discord

SideQuest can also run as a Discord bot for multiplayer sessions. Instead of one person typing at a terminal, every player gets their own input in a shared Discord channel.

```bash
sidequest-discord
```

In Discord mode:
- Type your actions directly in the game channel — no slash commands needed
- The AI narrates in rich embeds with formatted text
- Scene illustrations and character portraits appear inline
- Each player can have private knowledge the others don't see
- Voice channel integration streams narration and music

The Narrator manages turn order and keeps the story flowing for the whole group.

## Tips for New Players

- **Be specific.** "I search the room" is fine. "I check under the loose floorboard near the hearth" is better — it gives the AI something to work with.
- **Talk to NPCs.** They have their own personalities, goals, and knowledge. Some will lie to you. Some will help you for a price. All of them are more interesting than they first appear.
- **Don't be afraid to fail.** Failure creates the best stories. A botched heist, a negotiation gone wrong, a fight you barely survive — these are the moments you'll remember.
- **Use freeform text.** You're not limited to menu options. Type whatever you want your character to do. The weirder, the better — the AI loves creative problem-solving.
- **Save often.** Use `/save` before risky decisions. You can always come back to a save point.
- **Give it a moment.** The AI thinks before it responds — responses typically take a few seconds. Complex scenes with combat or multiple NPCs take longer. This is normal.
