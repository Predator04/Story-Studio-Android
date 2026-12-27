# Unlocking original stories on a 2017 Teddy Ruxpin

For owners who bought the extra stories in 2017 and lost them when the official Teddy Ruxpin app was discontinued.

The unlock codes were first published by the [Teddy-Ruxuments](https://github.com/pagonis76/Teddy-Ruxuments) project. This page explains why they work and walks through using them. It is written from tests on one bear on 26 December 2026. See [What is verified](#what-is-verified) for the limits of that testing.

## How it works

Teddy keeps two separate things:

- **Story files** on his internal drive, in the `Books` folder: `Story01.bin` to `Story10.bin`, plus `Intro.bin` and `Idle.bin`. All ten original stories are on every bear from the factory. Plug Teddy into a computer with a USB data cable and the drive appears.
- **A locked or unlocked list** in his own memory. His right hand button only steps through unlocked stories, and he declines any request for a story that is not on the list.

Buying a story in 2017 made the app send its unlock code to the bear, which added the story to the list. If the list later loses a story, the file is still there, but Teddy answers "declined" whenever that story is requested. Sending the unlock code again adds the story back to the list.

Nothing is written to the story files. The greeting, the other stories and custom slots are not touched. There is no known way to remove a story from the list again.

## The codes

Teddy's messages start with `AA`, then a length byte, a command byte, the data and a checksum. Every byte after `AA` adds up to a multiple of 256.

| Step | Bytes to send | Teddy answers |
| --- | --- | --- |
| Enter app mode | `AA 02 0C 00 F2` | `AA 02 8C 00 72` |
| Unlock a story | see the table below | |
| Leave app mode | `AA 02 0D 00 F1` | |
| Read the list | `AA 02 01 00 FD` | `AA … 81 …`, see below |

App mode is what lets Teddy accept an unlock. Always finish with **Leave app mode** so he is interactable again. If the connection drops before you send it, reconnect and send it.

The unlock code for story **N** is `AA 03 11 00 N` plus its checksum:

| Story | Unlock code | Title |
| --- | --- | --- |
| 1 | `AA 03 11 00 01 EB` | All About Bears |
| 2 | `AA 03 11 00 02 EA` | The Airship |
| 3 | `AA 03 11 00 03 E9` | Captured by Mudblups |
| 4 | `AA 03 11 00 04 E8` | Wooly and the Wizard |
| 5 | `AA 03 11 00 05 E7` | The Missing Princess |
| 6 | `AA 03 11 00 06 E6` | Grubby's Romance |
| 7 | `AA 03 11 00 07 E5` | The Day Teddy Met Grubby |
| 8 | `AA 03 11 00 08 E4` | Teddy Ruxpin's Birthday |
| 9 | `AA 03 11 00 09 E3` | Teddy Ruxpin's Christmas |
| 10 | `AA 03 11 00 0A E2` | Teddy Ruxpin Lullabies |
| 11 | `AA 03 11 00 0B E1` | |
| 12 | `AA 03 11 00 0C E0` | |
| 13 | `AA 03 11 00 0D DF` | |
| 14 | `AA 03 11 00 0E DE` | |
| 15 | `AA 03 11 00 0F DD` | |
| 16 | `AA 03 11 00 10 DC` | |
| 17 | `AA 03 11 00 11 DB` | |
| 18 | `AA 03 11 00 12 DA` | |
| 19 | `AA 03 11 00 13 D9` | |
| 20 | `AA 03 11 00 14 D8` | |

Stories 11 to 15 were sold as downloads and are not on the bear unless their files were copied into the `Books` folder. Slots 16 to 20 are for stories of your own. In both cases the file has to be on the bear before the code does any good.

## How to do it with nRF Connect

nRF Connect is a free Bluetooth app for Android and iOS.

1. Unplug Teddy from USB. Turn him on and press the Bluetooth button on his back. The light flashes green. Teddy takes one connection at a time, so close anything else that is connected to him.
2. Scan in nRF Connect and connect to **TeddyRuxpin-XXXX**.
3. Find the unknown service `a08d0001-ad34-43c8-a046-0744bad310f4`. It has two characteristics:
   - `a08d0003-ad34-43c8-a046-0744bad310f4` is **Notify**. Teddy talks here. Tap its down arrow to listen.
   - `a08d0002-ad34-43c8-a046-0744bad310f4` is **Write**. Teddy listens here.
4. Write these to the Write characteristic one at a time, as a byte array, leaving a couple of seconds between them:
   1. `AA 02 0C 00 F2`. The log should show `AA 02 8C 00 72`.
   2. The unlock code for **one** story, for example `AA 03 11 00 04 E8`.
   3. `AA 02 0D 00 F1`.
5. Read the list to confirm. Write `AA 02 01 00 FD`. Teddy answers with `AA`, a length, `81`, then the story numbers as two bytes each, then a checksum. For example `AA 17 81 00 01 00 02 00 03 00 04 00 07 00 0A 00 10 00 11 00 12 00 13 00 14 F3` lists stories 1, 2, 3, 4, 7, 10, 16, 17, 18, 19 and 20.
6. Repeat steps 4 and 5 for each story you want to unlock, **one story per pass**.
7. Disconnect. Press Teddy's right hand (on your left when you face him) to step through his stories.

Two things catch people out:

- **Unlock one story at a time.** Teddy needs a moment to store each unlock and ignores a code that arrives too soon after the last one. In one test, seven codes sent 0.8 seconds apart stored only the first, fourth and seventh. Reading the list between codes gives him that moment.
- **A long list arrives in pieces.** The radio link carries 20 bytes per message, and a list of more than eight stories is longer than that. It arrives as two or more messages that have to be read as one. The example above comes as `AA 17 81 00 01 00 02 00 03 00 04 00 07 00 0A 00 10 00 11 00` followed by `12 00 13 00 14 F3`.

## How to do it on a PC

`tools/unlock_originals.py` in this repository does the same steps over the PC's own Bluetooth. It needs Python 3.11 or newer and the [bleak](https://pypi.org/project/bleak/) library:

```
pip install bleak
python unlock_originals.py
```

Turn Teddy on with the flashing green light, then follow the prompts. The script reads the list, shows which of stories 4 to 10 are locked, asks before changing anything, and unlocks one story per pass. After each one it reads the list again and confirms the story is there before going on. It reads split lists correctly, leaves app mode even if something goes wrong, and stops if Teddy is playing a story or if any earlier book disappears from the list.

| Option | Effect |
| --- | --- |
| `--check` | Read the list only. Change nothing. |
| `--ids 5,6` | Choose the stories to unlock. The default is 4 to 10. |
| `--play 4` | Start that story at the end, so you can hear it work. |

Each code is sent at most twice per story in one run. If a story is still locked after that, the script says so and stops. It was tested with bleak 3.1.0 on Windows 11.

## What is verified

Tested on one bear, `TeddyRuxpin-61D1`, on 26 December 2026. Its firmware version is unknown.

Verified on that bear:

- Entering app mode is answered with `AA 02 8C 00 72`.
- After unlock codes for stories 4 to 10 were sent, the list contained stories 4, 7 and 10. The codes work for the original stories.
- A request to play story 4 was then accepted, with `AA 02 83 00 7B`.
- Seven codes sent 0.8 seconds apart stored only the first, fourth and seventh.
- A list of eleven stories is 26 bytes long and arrived as a 20-byte and a 6-byte message.

Not confirmed when this was written:

- Stories 5, 6, 8 and 9 on the same bear.
- Sound from the speaker after the unlock. The play request was accepted, but nobody had yet confirmed hearing the story.
- The script's one-at-a-time sequence on the real bear. Its list reading was run on the bear. The rest was rehearsed against a simulated bear only.
- Any other bear or firmware version.

Reported by the Teddy-Ruxuments project and not tested here: the codes for stories 11 to 20, and that a bear which stops playing downloaded stories needs the codes sent again.

If you try this, results from other bears are welcome in the issues of this repository. Please include the bear's name from Bluetooth, what the list showed before and after, and which steps worked.

## Further reading

- [Teddy-Ruxuments](https://github.com/pagonis76/Teddy-Ruxuments): the unlock codes, custom stories and a replacement for the lost story 13.
- [Teddy Ruxpin on the Exploitee.rs wiki](https://wiki.exploitee.rs/index.php?title=Teddy_Ruxpin): the `SNXROM` story file format.
- [Dissecting Teddy Ruxpin, DEF CON 26](https://www.youtube.com/watch?v=C7SIL_JNSto): the hardware teardown behind much of this.
