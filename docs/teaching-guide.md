# For teachers

This page is for people who want to use the repository in a course. Students do not need it.

## What it is good for

The project covers one complete system, from the pin of a processor to the picture on the screen, small enough to be read in full. It fits into courses on digital design, computer architecture, embedded systems and circuit board design. The level is second year at university or a strong technical school class. Students should have seen binary numbers and logic gates. VHDL can be learned along the way, for reading at least.

No hardware is needed. Everything in lessons 1 to 5 runs on a normal PC with free software.

## A plan for six sessions of 90 minutes

| Session | Topic | Read before | In class | Homework |
|---|---|---|---|---|
| 1 | The computer from TV; first simulation | [History](history.md) | [Lesson 1](lessons/01-first-simulation.md) up to the 27 runs | Exercise 3 |
| 2 | Bus cycles | Lesson 1 | [Lesson 2](lessons/02-z80-bus-cycles.md), exercise 2 in pairs | Exercise 1 |
| 3 | Voltage, pins, conflicts | Lesson 2 | [Lesson 3](lessons/03-connecting-two-worlds.md), block diagram on the wall | Exercise 5, on paper |
| 4 | Speed | Lesson 3 | [Lesson 4](lessons/04-the-speed-problem.md), exercise 6 | Exercise 7 |
| 5 | Testing | Lesson 4 | [Lesson 5](lessons/05-can-your-test-fail.md), contest: whose mutant survives (exercise 8)? | Report on own mutant |
| 6 | Board, cost, review | Lesson 5 | [Lesson 6](lessons/06-from-code-to-board.md), review of one schematic sheet in groups | One of the ★★★ exercises |

If you only have one session, take lesson 1 and lesson 5. They need the least preparation and lead to the best discussions.

## Learning goals

After the course, students can

1. read a timing diagram and compare it with a data sheet,
2. explain setup time, hold time, bus conflict and metastability with an example,
3. run a simulation, change a design and judge the result,
4. explain why a passed test alone proves little, and what to do about it,
5. justify a design decision including its price.

## Practical hints

- **Install GHDL before the first session.** It is the most frequent obstacle. The simulations also run on GitHub: after a push, the page *Actions* of a fork shows the results.
- **Computing time:** the interface simulation takes seconds. The whole computer takes one to several minutes, booting the original software about ten. Start it before the break.
- **Solutions** to the ★ and ★★ exercises are on the exercise page, folded in. If you use exercises for grading, change the numbers.
- **AI:** the design was made with an AI, and [the project story](project-story.md) says so openly. Good starting question for a discussion: what would you need to know in order to find a mistake in it? The page [Do AI-assisted hardware designs really work?](do-ai-designs-work.md) gives evidence, sources and predictions to argue about. A task for a seminar: find a ninth case that was really built.
- **The repository contains real gaps.** The [open points](open-points.md) are not staged. They make good topics for a thesis.

## Licence for teaching

You may copy, change and hand out the texts and pictures as long as you name the source and pass on your version under the same terms (CC BY-SA 4.0). Program code and hardware files have their own licences, see the [README](../README.md#licence).
