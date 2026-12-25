# tspud-apple-silicon

An experiment: can *The Stanley Parable: Ultra Deluxe* run natively on Apple
silicon Macs, without Rosetta?

**Status: research. There is no working port yet.**

The Mac version is built with Unity 2019.4.33f1, which has no arm64 Mac player.
Its game code is portable Mono assemblies. The open question is whether its
scenes and assets can be moved to a newer Unity version that does support arm64.

## What is here

Only our own scripts, build files and notes. You need your own copy of the game.
This repository contains no game files and never should: no assets, assemblies,
decompiled code, shaders, audio, video or converted output.

`scripts/check_clean.py` blocks unexpected file types, binaries, large files and
personal paths. It cannot recognise decompiled source, so a person must review
every `.cs` file before it is committed.

Turn on the check after cloning:

```sh
git config core.hooksPath .githooks
```

## Legal

Unofficial and not affiliated with Crows Crows Crows, Galactic Cafe or Unity.
Our own scripts and notes are under the [MIT licence](LICENSE). It does not cover
the game, Unity or any other third-party software.
