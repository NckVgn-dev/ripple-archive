# Pip sample: a 10-second 3D test render on your own PC

`pip_sample.py` builds a short 3D cartoon clip of Pip the duckling. The clip is 9:16 at 1080x1920 with synthesized music and sound effects, and Blender renders it on your graphics card.

**It's fully isolated:**
- Nothing is uploaded, and it needs no internet or accounts.
- It only writes into its own `pip_sample_output` folder, next to the script.
- It doesn't touch your channel, your existing clips or your shorts pipeline.
- To undo it, delete this folder.

## What's in the 10 seconds

| Time | What happens |
|---|---|
| 0:00 | Full-frame foam. Pip bursts out with a "POP!" and the camera pulls back. |
| 0:01–0:03 | Pip hops on the beat with squash and stretch, and blinks. |
| 0:04–0:06 | Pip puffs their cheeks and blows a big rainbow bubble that wobbles. |
| 0:06–0:08 | The bubble pops into red and blue mini bubbles that bounce on the beat while Pip hops between them. |
| 0:08–0:10 | Pip winks and dives into the foam. The camera pushes in to full-frame foam, which matches the first frame, so the clip loops seamlessly. |

The clip includes bouncing captions and a synthesized melody with pops, plinks and a slide whistle.

## How to run it

1. Install **Blender 4.2 or newer** from https://www.blender.org/download/ (it's free).
2. Open a terminal in this folder.
3. Run one of these commands:

**Windows** (change the path to match your Blender version):
```
"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" -b -P pip_sample.py -- --preview
```

**macOS:**
```
/Applications/Blender.app/Contents/MacOS/Blender -b -P pip_sample.py -- --preview
```

**Linux:**
```
blender -b -P pip_sample.py -- --preview
```

Start with `--preview` (540x960; usually a few minutes on a modern GPU). When you like the result, run the same command without `--preview` for full 1080x1920.

## Options

| Option | What it does |
|---|---|
| `--preview` | Half resolution and fewer samples, for a quick look |
| `--still 230` | Renders one frame as a PNG, to check the look in seconds |
| `--engine cycles` | Uses Cycles, which is slower but better quality. It uses your GPU automatically (NVIDIA OptiX/CUDA, AMD HIP, Intel oneAPI or Apple Metal). |
| `--frames 1-60` | Renders only part of the clip |
| `--out D:\test` | Writes the output somewhere else |

The default engine is EEVEE, Blender's real-time renderer and the fastest choice on a GPU. If EEVEE gives an error, your graphics driver is probably too old; update it or use `--engine cycles`.

## Output

You'll find these files in `pip_sample_output/`:
- `pip_sample_preview_0001-0300.mp4` (or `pip_sample_1080x1920_0001-0300.mp4`): H.264 video with AAC audio
- `pip_sample_audio.wav`: the soundtrack on its own
