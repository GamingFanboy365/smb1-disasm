# How the game is put together

An overview of the retail program, as the annotations describe it. Names
are the ones used in `annotations/`; every address here can be looked up in
the generated `build/prg.s`.

## One frame

`Reset` sets the hardware up, clears RAM and then idles forever. Everything
else happens in `Nmi`, once per vertical blank, in this order:

1. sprite DMA from `$0200` and one queued VRAM buffer (`VramBufferSelect`)
2. the sound engine (effects on square 1, square 2 and noise, then music)
3. controllers, `FrameTimers` (every frame) and `IntervalTimers` (every
   21st frame), and the random generator
4. the sprite-0 split: the status bar stays put while the playfield scrolls
5. one step of the current game mode, unless the game is paused

Because the game logic runs inside the NMI after the uploads, whatever it
queues this frame reaches the screen on the next one.

## Modes, tasks and engine states

`GameMode` picks the top-level handler, and `GameModeTask` steps through its
list:

| GameMode | Handler | Tasks |
|---|---|---|
| 0 title | `Mode_Title` | `Task_InitTitle`, `ScreenSetupTasks`, `Task_TitleLives`, `TitleMenu` |
| 1 in game | `Mode_InGame` | `Task_InitArea`, `ScreenSetupTasks`, `Task_StartArea`, `Mode_InGameMain` |
| 2 victory | `Mode_Victory` | the walk to the end of the castle, the messages, the end |
| 3 game over | `Mode_GameOver` | `GameOver_Init`, `ScreenSetupTasks`, `GameOver_Wait` |

`ScreenSetupTasks` is shared: it draws the screen for the mode step by step
(`ScreenTask`), one step per frame.

During play, `EngineState` says what the player is doing:

| EngineState | Meaning |
|---|---|
| 0 | entering an area |
| 1 | climbing out of the area on a vine |
| 2 | going into a pipe sideways |
| 3 | going down a pipe |
| 4 | sliding down the flagpole |
| 5 | walking into the castle |
| 6 | life lost (after the death tune) |
| 7 | entrance animation (walking into a pipe before the level) |
| 8 | normal play |
| 9, $0A | growing, shrinking |
| $0B | dying |
| $0C | flashing after a fire flower |

The title screen runs the same engine for its demo: `PlayDemoInput` feeds
`Joypad1` from a table, and losing a life sends it back to the title.

## Objects

Every moving thing shares one set of arrays, indexed by object number:

| Objects | What |
|---|---|
| 0 | the player |
| 1-6 | enemy slots 0-5 (slot 5 is the power-up, the flag and the vine) |
| 7-8 | the player's two fireballs |
| 9-12 | block objects: a bumped block, or the pieces of a shattered brick (X and X+2) |
| 13-21 | misc objects: hammers and coins popped out of blocks |
| 22-24 | air bubbles |

The base addresses are the player's: `PlayerX` (`$86`), `PlayerPage`
(`$6D`), `PlayerY` (`$CE`), `PlayerYHigh` (`$B5`), `PlayerXSpeed` (`$57`),
`PlayerYSpeed` (`$9F`) and so on, so `EnemyX` is `PlayerX + 1`, a fireball's
X is `PlayerX + 7`, and the routines take the object number in X. Enemy
behaviour is chosen by `EnemyId`; the list of ids is in
`annotations/55-enemy-ids.txt`.

Collisions use bounding boxes (`BoundBoxes`, four bytes per object, built
from the screen-relative position), and the background is checked through
the block buffer with a set of probe points per object kind
(`BlockProbeX` / `BlockProbeY`).

## Movement units

- Horizontal speed: one byte, high nibble whole pixels and low nibble
  sixteenths, so `$28` is 2.5 pixels per frame. Running tops out at `$28`,
  walking at `$18`, swimming at `$10`.
- Vertical speed: whole pixels per frame in `PlayerYSpeed`, plus a
  fraction byte in 1/256 (`PlayerYSpeedFraction`). Gravity is added to the
  fraction every frame; the player falls at most 4 pixels per frame.
- A jump's starting speed and gravity come from the horizontal speed when
  it starts, in five bands (`PlayerSpeedAbs` below 9, $10, $19, $1C, and
  above): -4 pixels per frame in the slow bands and -5 in the fast ones.
  Swimming strokes start at -1.5, or -1 in a whirlpool.
- While A is held and the player is still rising, the lighter jump gravity
  applies; letting go switches to the heavier fall gravity. This is what
  makes short and long jumps.

## Building the level

An area is a header plus a list of two-byte objects ($FD ends it), and a
separate list of enemies. As the screen scrolls, `RunAreaParser` builds one
column at a time into `MetatileColumn`:

1. area objects that cover this column (up to three in progress at once)
2. background scenery, repeating every three pages (`SceneryColumns`)
3. foreground pattern and terrain rows (`ForegroundColumns`, `TerrainBits`)

The column is then drawn into the nametable and copied into the block
buffer at `$0500` (two screens of 13 rows by 16 columns), which is what
collisions read. Scenery that the player passes in front of is stored as
empty. When an area starts on a later page, `CatchUpPage` makes the parser
apply the scenery changes on the earlier pages first.

## Timers

- `FrameTimers` (`$0780` onward) count down every frame.
- `IntervalTimers` (`$0795` onward) count down every 21 frames; the star
  (35 ticks) and the title idle timer are among them.
- The game timer loses one unit every 24 frames.

## Sound

Game code asks for sounds by setting bits in the queues (`SfxQueue1`,
`SfxQueue2`, `NoiseSfxQueue`, `MusicRequest`, `AreaMusicRequest`), and the
sound engine picks them up in the next NMI. Music data is read per channel:
square 2 carries the main track and the note lengths, square 1 packs pitch
and length in one byte, and the noise track loops on its own. While music
plays, both squares follow a volume curve that depends on the tune (see the
notes at `MusicEnvelopeStart`).
