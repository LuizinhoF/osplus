# OSPlus design principles

**Design the experience we want players to have. Then determine how to build it.**

Apply these principles to screens, controls and the systems behind them. The right technique depends on the situation. Keep the [product boundaries](product.md#boundaries) and [gameplay principles](game/design-principles.md) in view.

## Start with what the player expects

An implementation limitation shouldn't dictate the player experience. Describe the outcome in the player's words before choosing a widget, hook or storage model. If the first approach falls short, check whether the limit belongs to that approach or to the game itself. Explore alternatives. If a real limit remains, explain what players lose, what alternatives cost and which tradeoff you recommend.

In [Free Practice](features/party-practice.md#start-and-retry), removing a bot destroys its in-game character. The player still expects Retry to bring back the last lineup. Recreating that bot is our job.

## Let the layout explain the actions

Group controls by what they affect. Give the next likely action visual priority. In Practice, **Save** belongs beside the setup's name. **Start** and **Retry** belong together where players launch a drill. If players need a paragraph to tell the three apart, revisit the arrangement. Use brief help where a mechanic is genuinely unfamiliar.

## Protect play

Keep the Core readable and leave aiming, movement and shortcuts under the player's control. Check visibility and input separately. Even a transparent button can intercept a Strike. When a player deliberately opens chat or an editor, give it focus and reliably return control on close or interruption.

## Make experimentation cheap

Distinguish trying a change, applying it and overwriting saved work. Prefer immediate feedback and Undo for recoverable edits. When an action would discard meaningful work, show what would change and let the player cancel without losing it.

Suppose a player changes a bot's wait from 300 ms to 350 ms after a run, then removes it. **Undo removal** brings it back with the 350 ms edit. **Retry** brings it back with the original 300 ms wait. Neither overwrites a saved setup.

## Design for the hundredth use

Walk through discovery, a quick repeat, changing one thing, recovering from a mistake and getting a match midway. Notice every repeated click, wait and lost selection. Let players get back to what they were doing quickly.

## Respect attention

Keep the information needed for the current decision visible. Reveal detail when it becomes useful. Show **Undo removal** only while there's a bot to restore. A reward notification can wait until the player can look away from the Core.

## Speak the player's language

Use familiar game terms and verbs that predict the result. Distinguish where a bot aims from when it strikes. Check that labels still make sense in context in each supported language. If something fails, say what happened, what was kept and what the player can do next.

## Make OSPlus feel part of Omega Strikers

Keep what works, like the native Friends screen. Redesign a whole screen or override behavior when that serves the player better. Carry forward the game's visual language and familiar controls. Identify the actions, navigation, settings and data players rely on. Decide which to preserve, which to change deliberately and how players recover if OSPlus is unavailable. Record [consequential decisions](decisions/README.md#when-to-record-a-decision).

## Check the experience in context

Use mockups to judge hierarchy and automated checks to verify behavior. Test input, timing and interruptions in the game. For example, aim and click across former button positions during play. Report what you actually exercised and what remains uncertain.

## Applying this to unlockables

Imagine earning an emote just as a match is found. Can the player find it afterward, see why they earned it, preview it without changing their loadout and equip it where they already manage emotes? If a connection drops, can they tell whether the change stuck? A failed ownership check should never tell a player they lost a reward.

Those questions guide the design. The reward rules and the way progress is stored are separate feature decisions.
