# World Interaction Guide

How SideQuest's world works, and what to expect as a player.

## The Contract

SideQuest is collaborative storytelling. You and the AI are building a story together. You control your character — what they do, say, think, and feel. The AI controls everything else: the world, the NPCs, the weather, the consequences.

This means:

- **You will never be told what your character does.** The AI describes the world's response to your actions. It will never narrate your character speaking, acting, thinking, or feeling without your input.
- **The world will surprise you.** NPCs have their own agendas. Plans go sideways. Consequences ripple outward in ways you didn't predict. This is a feature, not a bug.
- **There are no wrong answers.** The game responds to whatever you type. There's no "correct" approach to any situation.

## How Actions Work

Type what your character does in natural language. The system figures out the rest:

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
- **Progression is natural.** Your character's affinities (combat, stealth, lore, etc.) grow through what you actually do, not through XP grinding. Fight often and your Iron affinity rises. Persuade often and your Silver Tongue sharpens.
- **No dice rolling.** The AI considers your character's stats, the situation, and the genre's rules to determine outcomes. You just play.
- **Inventory is sensible.** You have a carry limit, but the game doesn't make you count arrows. Important items get attention; mundane gear is assumed.

## Genre Packs

The genre pack is the world's DNA. It determines:

- What races and classes are available
- How much magic exists and how people react to it
- What the world looks like, sounds like, and feels like
- What music plays during exploration, combat, and rest
- What kind of items you'll find
- How characters advance
- What NPCs you'll meet

Switch genres with `sidequest --genre <name>` and you're in a completely different world. Same engine, entirely different experience. See [genre-packs.md](genre-packs.md) if you want to create your own.
