# History: the computer that came with a TV show

In January 1984 a third-programme TV channel in northern Germany began to teach its viewers how to build a computer. Not how to use one, and not how to program one that came in a box: how to solder one together, test it, and understand every signal in it. The machine was called the **NDR-Klein-Computer**, NKC for short.

The name hides a pun. *NDR* is the broadcaster, Norddeutscher Rundfunk (North German Broadcasting). *Klein* is German for "small", and it is also the surname of the designer, Rolf-Dieter Klein [1].

## The problem Klein wanted to solve

Klein was an electrical engineer from Munich who wrote for the computer magazine *mc*. In the preface of his 1983 book *Mikrocomputer selbstgebaut und programmiert* ("Microcomputers, self-built and programmed") he describes the situation of a beginner: finished computers are expensive and poorly documented, circuit diagrams are often missing, and the software is a closely guarded secret [2].

His answer was a set of small circuit boards that anyone could build, each one explained, tested on its own, and then combined with the others. Circuit diagrams and board layouts were printed in the book, and chapters ended with questions for the reader [2]. The book already names the company that sold the boards: Graf Elektronik Systeme in Kempten, in the south of Bavaria.

## On air

The series started on 9 January 1984 on the shared third channel of the broadcasters NDR, Radio Bremen and SFB. It had 26 episodes [3], each about 15 minutes long [1]. The episode titles show how it worked [3]:

- Episode 5: *Geschafft: Er schwingt* ("Done it: it oscillates"). The clock generator works.
- Episode 6: *Der Nichtstu-Befehl* ("The do-nothing instruction"). The processor runs its first instruction, NOP.
- Episode 7: *Dem Speicher auf der Spur* ("On the trail of the memory").
- Episode 10: *Roboter steuern* ("Controlling robots").
- Episode 20: *Die Landung auf dem Mond* ("Landing on the Moon").

Viewers could buy the parts as a kit from Graf or from a shop called Elektronikladen in Detmold [1][4]. The publisher Franzis added books, special issues of *mc* and video cassettes, and the toy maker fischertechnik supplied a robot kit [1].

Bavarian television picked the course up in autumn 1984. At a school in Markt Schwaben near Munich, 45 pupils built two of the computers in step with the broadcasts. Klein visited them, and a TV crew filmed the group [5]. The accompanying programme *ComputerTreff* ("Computer meeting point") outgrew the kit, became a general computer magazine and ran until 2003 [6].

> **When sources disagree.** Several pages say that the series was called *NDR-Klein-Computer* and that Klein presented it. The TV database lists the title as *Einführung in die Mikroelektronik* ("Introduction to microelectronics"), with Thomas Naumann as presenter and Klein as co-author and participant [3]. The kit maker uses that title too [7]. We follow the database. Checking who copied from whom is part of the work, in history as in engineering.

## One card at a time

The NKC has no motherboard full of chips. It has a **bus**: a plain board with sockets, all wired in parallel. Every function is a card that plugs into it. You could start with a single processor card and stop there, or go on for years.

| Card | Job |
|---|---|
| SBC2 | a complete small computer on one card: Z80 processor, ROM, RAM |
| CPU Z80 | the larger processor card for the full system |
| ROA64, BANKBOOT | memory, and switching between banks of memory |
| GDP64 | graphics, built around the EF9366 graphics processor from Thomson, with four screen pages |
| KEY | keyboard |
| IOE | general input and output: lamps, switches, motors |
| CAS, FLO | storage on cassette tape, later on floppy disk |
| SER, SOUND | serial port, sound |

The processor was a card as well, so it could be replaced. Owners moved from the 8-bit Z80 to the 68008 and 68000. In August 1986 the trade paper *Computerwoche* announced a 32-bit card with a 68020 for 1700 marks [8].

The software followed the same idea. The **Grundprogramm** ("base program") let beginners enter machine code and drive a turtle across the screen, borrowed from the teaching language Logo. **Gosi** was a small Logo-like language. **EZASS** was an assembler, **HEXMON** a monitor program. **Flomon** started the machine from a floppy disk and opened the door to CP/M, the standard operating system of 8-bit business computers [9]. The 68000 machines later got a system of their own, JADOS.

## What became of it

The fast years ended with the 1980s. Schools moved to MS-DOS PCs; the one in Markt Schwaben received its first in November 1986 [5]. Graf edited the customer magazine *LOOP* until 1991, and says that a kit is now in the Deutsches Museum in Munich [7]. The magazine *mc* closed in 1996 [10].

The computer did not disappear. Owners met again from 2004 on and exchanged ROMs, floppies and new circuits [11]. In 2017 and 2018, enthusiasts redrew the original boards and had them manufactured again, and a wiki documents the new edition [1][12]. There are emulators, too.

The boldest step replaces the rare old chips by programmable logic. The GitHub user *avg67* publishes an NKC graphics card, and even a whole NKC, as a design for an FPGA board that is smaller than a credit card [13]. This repository builds on that work.

The Z80 itself went on sale in 1976. In April 2024 its maker Zilog announced the end of the classic stand-alone chip, with last orders accepted until 14 June 2024 [14]. After 48 years, a chip you can hold, probe and halt with your own clock is no longer something you can simply order from the factory.

## Timeline

| Year | Event |
|---|---|
| 1976 | Zilog brings out the Z80 |
| 1981 | first issue of *mc*; according to Graf [7], a CP/M computer kit made together with *mc* |
| 1983 | Klein's book *Mikrocomputer selbstgebaut und programmiert* |
| 1984 | TV series starts on 9 January; Bavaria follows in autumn |
| 1986 | 68020 card |
| 1987 | Klein's book *Rechner modular* ("Modular computer") describes the finished Z80 system |
| 2004 | first owners' meeting of the revival |
| 2017 | new edition of the boards; Klein talks about the origins at a festival in Berlin [15] |
| 2024 | end of the stand-alone Z80 |

## What this project borrows from 1984

The idea behind the NKC was that you understand a computer by building it, one card at a time, and by testing each part before adding the next. We keep that idea and change the material. The cards are now blocks on one circuit board, and most of them live inside an FPGA.

| 1984 | In this project |
|---|---|
| CPU Z80 | a real Z80 in a socket. The one part we did not want to simulate away. |
| BUS | level shifters and an interface block in the FPGA; there are no card slots |
| ROA64, BANKBOOT | 16 banks of 64 KB in the FPGA's memory, still switched through port C8h |
| GDP64 | graphics block in the FPGA at the old port addresses, with HDMI output |
| KEY | USB keyboard; a small microcontroller translates it for the FPGA |
| IOE | real logic chips on the Z80 bus at ports 30h and 31h |
| SOUND, SER | blocks in the FPGA |
| CAS, FLO | not included; an SD card takes their place |

The original ROMs still run on it, so far in simulation. When the base program draws its menu, it uses the same commands as on the original card.

Klein's method also has a modern counterpart here. He told builders to measure each stage with a logic probe before inserting the next chip. We write a test bench for each block, and then break the block on purpose to see whether the test notices.

How this project came about is told in [project-story.md](project-story.md).

## Sources

Most sources are in German. We checked claims against at least one of them; where only one weak source exists, the text says who claims it.

1. Wikipedia (German): [NDR-Klein-Computer](https://de.wikipedia.org/wiki/NDR-Klein-Computer)
2. Rolf-Dieter Klein: *Mikrocomputer selbstgebaut und programmiert*. Franzis, Munich 1983, ISBN 3-7723-7161-2
3. fernsehserien.de: [Einführung in die Mikroelektronik](https://www.fernsehserien.de/einfuehrung-in-die-mikroelektronik) and its [list of episodes](https://www.fernsehserien.de/einfuehrung-in-die-mikroelektronik/episodenguide)
4. Computermuseum Mannheim: [NDR Kleincomputer](https://www.computermuseum-mannheim.de/comp_nkc.htm)
5. julianehehl.de: [history of computers at the Franz-Marc-Gymnasium, Markt Schwaben](https://julianehehl.de/test-ndr/ndr-franz-marc.htm), written by a teacher in 1989
6. Wikipedia (German): [ComputerTreff](https://de.wikipedia.org/wiki/ComputerTreff)
7. Gerd Graf, founder of Graf Elektronik Systeme: [Über mich](https://www.gerd-graf.de/ueber-mich.htm) ("About me")
8. Computerwoche, 29 August 1986: [32-bit CPU card for the NDR computer](https://www.computerwoche.de/article/2826304/fuer-den-bekannten-ndr-kleincomputer-gibt-es-nun-auch-eine-32-bit-cpu-karte-die-von-graf-elektronik-systeme-in-kempten-vertrieben-wird-sie-enthaelt-einen-68020-laeuft-unter-cpm68k-kann-mit-fliesskomma.html)
9. Rolf-Dieter Klein: *Rechner modular*. Franzis, Munich 1987, ISBN 3-7723-8721-7
10. Wikipedia (German): [mc (magazine)](https://de.wikipedia.org/wiki/Mc_(Zeitschrift))
11. Owners' community: [nkcforum.de](https://nkcforum.de/)
12. Wiki of the new edition: [nkc-wiki.de](https://www.nkc-wiki.de)
13. avg67: [nkc on GitHub](https://github.com/avg67/nkc)
14. The Register, 22 April 2024: [Zilog to end standalone sales of the legendary Z80 CPU](https://www.theregister.com/2024/04/22/z80_cpu_end_of_sales/)
15. Rolf-Dieter Klein at the Vintage Computing Festival Berlin, 8 October 2017: [recorded talk, 49 minutes](https://media.ccc.de/v/vcfb2017_-_71_-_de_-_201710081530_-_die_entstehung_des_ndr-klein-computers_-_rolf-dieter_klein)
