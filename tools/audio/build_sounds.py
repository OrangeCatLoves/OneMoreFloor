"""Builds the game's sound effects and music from downloaded CC0 sources (Claude Code, 4 Dec 2026).

Run with Blender, whose audio module (aud) reads, cuts, mixes and writes the files:
  blender --background --factory-startup --python tools/audio/build_sounds.py -- <sources folder> <output folder>

Sources (all CC0, logged in art-source/ASSET_LOG.csv); put them in <sources folder> under these names:
  kenney-music-jingles/    https://kenney.nl/assets/music-jingles   (the zip's Audio folder: "Sax jingles/...")
  kenney-interface-sounds/ https://kenney.nl/assets/interface-sounds (the zip's Audio folder)
  bsb-0020.ogg  https://bigsoundbank.com/applause-300-people-s0020.html
  bsb-0021.ogg  https://bigsoundbank.com/applause-600-people-s0021.html
  bsb-0236.ogg  https://bigsoundbank.com/shouts-and-applauses-of-teens-1-s0236.html
  oga-jazznbrass-loop.wav  https://opengameart.org/content/jazz-n-brass-loop (Emma_MA)
"""
import os
import shutil
import sys

import aud

args = sys.argv[sys.argv.index("--") + 1:]
SOURCES, OUT = args[0], args[1]
os.makedirs(OUT, exist_ok=True)


def src(*parts):
    return os.path.join(SOURCES, *parts)


def copy(name, *parts):
    """An unchanged copy of a source file."""
    shutil.copyfile(src(*parts), os.path.join(OUT, name))
    print("copied", name)


def write(name, sound, channels):
    """Writes Ogg Vorbis at 44.1 kHz."""
    layout = aud.CHANNELS_MONO if channels == 1 else aud.CHANNELS_STEREO
    sound.resample(44100, False).write(os.path.join(OUT, name), 44100, layout, aud.FORMAT_S16,
                                       aud.CONTAINER_OGG, aud.CODEC_VORBIS, 192000)
    print("wrote", name)


jingles = ("kenney-music-jingles", "Sax jingles")
interface = ("kenney-interface-sounds",)

# Answer stings: the right answer rises about 10 semitones, the mirror of the heart-lost phrase (SAX01), which falls about 10.
copy("SFX_AnswerRight.ogg", *jingles, "jingles_SAX02.ogg")
copy("SFX_GameOver.ogg", *jingles, "jingles_SAX07.ogg")
copy("SFX_AskAgain.ogg", *interface, "question_001.ogg")
copy("SFX_ButtonPress.ogg", *interface, "switch_002.ogg")

# Applause for a right answer: the 300-person recording's natural start, 4 s, fading over the last 1.4 s.
applause = aud.Sound.file(src("bsb-0020.ogg")).limit(0.6, 4.6).fadeout(2.6, 1.4)
write("SFX_Applause.ogg", applause, 1)

# Floor cleared: shouts and applause over the 600-person applause, 6 s, fading over the last 2 s.
crowd = aud.Sound.file(src("bsb-0021.ogg")).limit(0.8, 6.8).fadein(0.0, 0.3).fadeout(4.0, 2.0).volume(0.6)
shouts = aud.Sound.file(src("bsb-0236.ogg")).fadeout(3.3, 1.0).volume(0.65).delay(0.15)
write("SFX_FloorCleared.ogg", crowd.mix(shouts), 1)

# Music: the jazz loop, unchanged apart from Ogg compression (it loops cleanly end to start).
write("MUS_TriviaLoop.ogg", aud.Sound.file(src("oga-jazznbrass-loop.wav")), 2)
