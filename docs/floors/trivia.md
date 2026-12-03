# Floor spec — Trivia

id: `trivia` · Genre: Q&A · Status: draft

Items marked *(default — confirm)* were filled in by Claude Code so the floor can be built. The owner can change any of them.

## Goal (one line)
Trivia - Time to put your knowledge to a test

## How it plays
The lift door opens onto a game-show stage with a host and a cheering audience. The goal line plays and shows on each player's screen. The lift door is at the centre of the hall's back wall, facing the stage. Players walk down the centre aisle (a gentle ramp) and up the steps at either front corner of the stage to the 4 podiums, where they stand facing the audience. At a podium, a player presses **E** to get into position: the camera moves to the podium view and their screen shows the question, the options and the timer; **E** again steps out. No prompt shows on the player's screen: the big screen and the podium screens say how to get into position (owner, 4 Dec 2026). Once every player is in position, a Ready button appears at the center of the screen, and the first click from any player starts the questions. Nothing starts until everyone is in position (owner, 27 Nov 2026).

Each question and its 4 answers show on the big screen behind the players and on the podium screens. The players' TV at the front of the stage is gone (owner, 4 Dec 2026: unnecessary). Each player votes with their podium's buttons: ruby star, sapphire note, emerald gem, amber crown (owner, 4 Dec 2026; click an option, or press 1–4). Votes stay hidden until the question ends, and each player can change theirs until then. A question ends when every player has voted (a moment after the last vote) or when time runs out (owner, 27 Nov 2026). The team's final answer is the option with the most votes (2-1-1 counts).

## The vote
- **Right answer:** the team moves onto the next question.
- **Wrong answer:** the team loses 1 heart and moves onto the next question.
- **Tie** (two or more options share the most votes): the same question is asked again, once. A second tie costs 1 heart and the team moves onto the next question.
- **A player doesn't answer before the timer runs out:** their weight is distributed equally among the rest of the team, so only the votes cast count.
- **Nobody answers before the timer runs out:** 1 heart is lost immediately and the team moves onto the next question.
- **Timer:** 30 seconds per question (owner, 27 Nov 2026), tuned by playing. The question ends early once every player has voted.
- **Reveal:** after each vote, everyone's votes and the right answer show for about 3 seconds before the next question.
- **No points:** Trivia only costs hearts; the run's score stays the number of floors cleared.
- **Losing a heart** plays a sound for every player; no "−1" shows on screen (owner, 4 Dec 2026).

## Cleared when
The team has gone through all the questions for its level.

## Costs hearts
| Mistake | Hearts lost | What happens next |
|---|---|---|
| The team's final answer is wrong | 1, from the team | Next question |
| Nobody answers before the timer runs out | 1, from the team | Next question |
| The same question ties twice in a row | 1, from the team | Next question |

## Stops stalling
The timer on each question. A team that stops answering keeps losing hearts, 1 per question.

## Gets harder per level
| Level | What changes |
|---|---|
| 1 | 5 easy questions |
| 2 | 8 medium questions |
| 3 | 12 hard questions |

Past level 3 it stays at 12 hard questions. The questions get harder per level (owner, 27 Nov 2026).

## Solo vs co-op (1–4 players)
There's no difference between solo and multiplayer. A solo player's vote is the team's answer. All 4 podiums are there even with fewer players.

## Controls
Keyboard and mouse. No typing. At a podium, a player presses E to get into position; the camera moves to a fixed view over the podium towards the stage front, and the player clicks an option or presses 1–4.

## Size
A stage big enough for 4 podiums and the host, in a hall with an audience around it. Tuned by playing.

## Rooms
A game-show stage with an audience watching, as if on a live television show (`art-source/concept/floors/trivia/`). It is the only room for now, used at every visual tier, and is meant only for Trivia.

## Assets needed
Drafted by Claude Code from the concept images. Change anything.
- Room: curtains, balconies, stage lights and a gold lift door.
- A big question screen with a lit frame. The white screen fills the whole frame, with no side panels.
- 4 podiums, each with a small screen and 4 buttons (ruby star, sapphire note, emerald gem, amber crown), turned so the players face the audience.
- A host in a purple jacket with a microphone, and an audience in rows of seats. The owner wants them to look realistic and to move and jump around as if it's real, like the image.
- Effects: confetti and moving spotlights.
- Sounds: applause, right and wrong answer stings, button presses, music, and a heart-lost sound (in: Kenney's CC0 sax phrase, for the owner to approve by listening).
- On-screen: the Ready button, the title card, the question and its answers, the timer.

## Later variants (not being built now)
- Players type their answer in a text box on their screen.
- The platform below the room transforms into 4 sections with 4 different shapes for the options, something like Kahoot, and players stand on the correct one.
- 4 buttons spring up from the ground and players click one.
- A normal room instead of the game-show stage.

## Open questions
Answered 27 Nov 2026: 2-1-1 counts as a win for the 2; a tie re-asks once and a second tie costs 1 heart; votes are hidden and changeable until time runs out; Claude Code drafts a starter question bank (tagged easy, medium, hard) for the owner to review; the host and audience come from Mixamo.

Answered later on 27 Nov 2026: the questions get harder per level (level 1 easy, level 2 medium, level 3 and up hard); a question ends as soon as every player has voted.

Still open:
- The starter question bank (120 questions, 40 per difficulty) is ready for review: `Assets/_OneMoreFloor/Floors/Trivia/Data/TriviaQuestions.json`.
- Does "realistic" for the host and audience mean the style of the images, or photorealistic?
