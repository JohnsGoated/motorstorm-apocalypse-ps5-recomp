# MotorStorm: Apocalypse for PS5 (unofficial recompilation)

MotorStorm: Apocalypse (PS3, 2011) as a native program for a jailbroken PS5, with 60 pictures a second on a 4K output. It is not an emulator. The game's PowerPC and SPU code is translated to C and C++ ahead of time and compiled for the PS5. It is built on the Linux PC port [motorstorm-apocalypse-pc](https://github.com/millennium-h4x0r/motorstorm-apocalypse-pc) and the [ps3recomp](https://github.com/sp00nznet/ps3recomp) toolkit.

**No game files are included.** You need your own copy of the European disc, BCES00484. This is a fan project and has nothing to do with Sony Interactive Entertainment or Evolution Studios.

## What works

- Menus, videos, music, sound, saving, controller, and races on all the tracks of the disc
- 60 pictures a second in races. The game itself works out about 30 a second, as on the PS3. The other half are made in between, by drawing the scene again with the camera and everything in it moved halfway. Steering responds as it does at 30
- 4K output. The 3D picture is drawn at about 3150x1770 and enlarged; the PS3 drew 1280x720
- The game's 48 trophies go into the PS5's own trophy list. This is new and can be turned off, see [Trophies](#trophies)

Tested so far on one PS5 with firmware 12.40. Every track ran for a short test, and a few were raced from start to finish. What to expect:

- Very busy scenes drop below 60 for a moment. The first race on a track can stutter while its shaders are made
- Split-screen hasn't been tested on the PS5. Online play doesn't work
- Three of the disc's 39 tracks (Alcatraz) look unfinished, with grey walls. That seems to be how they are on the disc

## What you need

- A jailbroken PS5 that runs homebrew apps from `/data/homebrew/`, with about 10 GB free
- The European disc, **BCES00484 version 01.00**, as a decrypted `.iso` or a folder with `PS3_GAME` in it (one that RPCS3 can start). Other editions and the game's updates don't work
- On a PC: Python 3.8 or newer, and [RPCS3](https://rpcs3.net) with the PS3 firmware installed. RPCS3 decrypts the game's program, and the game loads fonts, certificates and its music decoder from the firmware

## Install

1. Download the zip from the latest release and unpack it.
2. In the unpacked folder, run this with your own paths:

   ```
   python setup.py PPSA30484 "D:\MotorStorm Apocalypse.iso" "D:\rpcs3"
   ```

   It checks that it's the right game, copies about 9 GB into the `PPSA30484` folder and makes the home screen pictures from the ones on your disc.
3. Copy the `PPSA30484` folder to `/data/homebrew/` on the PS5 and start the game from the home screen. If the tile doesn't show up with ShadowMount+, it looked before the copy was finished: open its page (`http://<PS5 address>:10101`), tick the option to reset attempts and scan again.

The release itself comes with a plain icon, because the game's artwork can't be shared. The PS5 keeps the icon it saw when the game was added, so if the plain one shows, delete the tile and add the game again.

If you installed the app from a store on the PS5, you still need the game's files: do the same steps on a PC and copy the finished `PPSA30484` folder over the installed one.

To update, copy the new files over the old ones, but keep your own `sce_sys` folder. Your saves are in `PPSA30484/user`.

Settings are in `PPSA30484/ms-env.txt`: `PS3RECOMP_RES_SCALE=2` draws for 1440p instead of 4K, `PS3RECOMP_FI=0` turns the pictures in between off.

After `setup.py` the folder holds the game's files, so don't pass it on.

## Trophies

At start-up the game makes a PS5 trophy set from the one on your disc. A game may not write to the console's trophy storage itself, so it sends a small helper program to the payload loader on port 9021 (elfldr). The helper adds two folders for this game and ends:

- `/user/trophy2/nobackup/conf/NPWR99899_00`
- `/user/home/<your user>/trophy2/nobackup/data/NPWR99899_00`

It reads the trophy file of another PS5 game on your account as a pattern and changes nothing in it, so your account needs at least one PS5 game with trophies. Without that or without the loader, you get a plain notification instead. Earned trophies are also kept in the app's own folder, so the ones you earned with 0.9.0 are carried over.

So far the set shows up in the PS5's trophy list, and the PS5 has accepted a test message. An unlock during play hasn't been checked yet. The trophies aren't real PSN trophies and this hasn't been tried on a console that is signed in to PSN, so stay offline. `MS_NATIVE_TROPHIES=0` in `ms-env.txt` turns it off, and deleting the two folders removes the game from the list.

## Build it yourself

You need Ubuntu 24.04 (WSL is fine), about 15 GB of space, 12 to 16 GB of free memory (WSL only gets half of the PC's memory unless you change it), and your own copy of the game. The game's translated code is made on your machine and is not in this repository.

```bash
sudo ./build.sh packages
./build.sh deps                    # pinned versions of everything below, 15 to 20 minutes
rpcs3 --decrypt PS3_GAME/USRDIR/EBOOT.BIN        # on a copy of the file
./build.sh lift EBOOT.elf           # about 15 minutes
./build.sh compile
./build.sh package                 # work/dist/PPSA30484, then setup.py as above
```

| Folder | What's in it |
|---|---|
| `toolkit/` | the changes to the PC port and its copy of ps3recomp: the pictures in between, 4K drawing, memory, speed |
| `lift/` | makes the translated code smaller and faster for the PS5, and reads the disc |
| `port/` | the PS5 side: start-up, threads, memory, screen, sound and controller, and the MP3 decoder |
| `profile/` | how often each function runs in a race, for the compiler |

## Credits

- [motorstorm-apocalypse-pc](https://github.com/millennium-h4x0r/motorstorm-apocalypse-pc) by millennium-h4x0r: the PC port this is built on. Most of the work of getting the game to run is theirs
- [ps3recomp](https://github.com/sp00nznet/ps3recomp) by sp00nznet and contributors: the recompiler and the PS3 system libraries
- [PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan), PS5_Mesa and PS5_PayloadSDK by mihawk-99: the Vulkan driver and platform layer
- [PS5 Payload SDK](https://github.com/ps5-payload-dev/sdk) by John Törnblom and contributors, and BlackBearReloaded's PS5 native app start-up code
- [RecompTrophy](https://github.com/cptlamarca/RecompTrophy) by lamarking: how to put trophies into the PS5's own trophy list
- [minimp3](https://github.com/lieff/minimp3) by lieff: the music decoder
- Mesa, glslang, FFmpeg and zlib

The port was made with Claude Code.

## Licence

GPL-3.0-or-later (see `LICENSE`), because the PS5 program is linked with GPL code. Parts from other projects keep their own licences, see `THIRD_PARTY.md`. None of this covers the game: MotorStorm: Apocalypse, its code and its data belong to their owners.
