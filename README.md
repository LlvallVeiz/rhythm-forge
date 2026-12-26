# rhythm-forge

Euclidean rhythm + polyrhythm toolkit in pure Python 3.12 (standard
library only, no dependencies). Generate maximally even rhythms with
Bjorklund's algorithm, transform and overlay patterns, stack layers
into polyrhythms, look up traditional clave/aksak patterns, render
everything to WAV with from-scratch drum synthesis, and analyse
performed onset times back into tempo and grid positions.

Notation everywhere: `x` = onset, `.` = rest, step 0 = the downbeat.

## Quick start

```console
$ python3 -m rhythm_forge euclid 5 16
E(5,16)
|x..x|..x.|.x..|x...|
|0   |4   |8   |12  |
onsets 5/16  density 0.312  intervals [3, 3, 3, 3, 4]  evenness 0.875

$ python3 -m rhythm_forge poly 3,4
grid 12 steps; coincidences at [0]
3 |x...x...x...|
4 |x..x..x..x..|
all |x..xx.x.xx..|
   ^             (^ = coincidence)

$ python3 -m rhythm_forge render --library son-clave-3-2 --out clave.wav --bpm 100 --voice click
$ python3 -m rhythm_forge render --poly 3,4 --out poly.wav --bpm 120 --bars 2
wrote poly.wav: 14 hits, 4.25s, 44100 Hz mono 16-bit

$ python3 -m rhythm_forge analyze 0,0.378,0.752,1.128 --steps-per-beat 2
bpm 79.79  step 376.0 ms  mean |error| 0.5 ms  max 2.0 ms
```

Or as a library:

```python
from rhythm_forge import euclidean, against, get_rhythm, render_pattern, write_wav

str(euclidean(3, 8))            # 'x..x..x.'  (tresillo)
euclidean(5, 16).intervals()    # [3, 3, 3, 3, 4]
against(3, 4).coincidences()    # [0] -- 3 against 4 only meet at the top
get_rhythm("rumba-clave-3-2").pattern

samples, info = render_pattern(euclidean(3, 8), bpm=120, bars=4, voice="kick")
write_wav("tresillo.wav", samples, info.sample_rate)
```

## What's inside

### Euclidean rhythms (`rhythm_forge/euclid.py`)

`euclidean(k, n)` distributes `k` onsets as evenly as possible over `n`
steps using Bjorklund's algorithm (the counts/remainders formulation,
structurally the Euclidean algorithm for gcd(k, n)). Every inter-onset
interval is ⌊n/k⌋ or ⌈n/k⌉ — maximal evenness, verified by property
test for all `k ≤ n ≤ 24`.

**Rotation convention:** Bjorklund's algorithm yields a necklace
(defined up to rotation). rhythm-forge normalises it so step 0 is an
onset, matching how these rhythms are written with the first hit on the
downbeat, and `rotate=` rotates right (onsets later) from there:

| rhythm | pattern |
|---|---|
| E(3, 8) tresillo | `x..x..x.` |
| E(5, 8) cinquillo | `x.xx.xx.` |
| E(5, 16) bossa-nova necklace | `x..x..x..x..x...` |
| E(7, 16) | `x.x.x..x.x.x..x.` |

### Patterns (`rhythm_forge/pattern.py`)

Immutable cyclic `Pattern` with parsing/formatting (`x..x | ..x.`),
rotation, complement/inverse, retrograde, concatenation, repeat,
LCM-length overlay (`or`/`and`/`xor` — overlaying a 3-step and a
4-step cycle gives the 12-step pattern of their phasing), density,
cyclic inter-onset intervals + histogram, an evenness measure
(`1 − stdev/mean` of the intervals), canonical necklace form for
rotation-equivalence checks, and linear + circular ASCII visualisation.

### Polyrhythms (`rhythm_forge/poly.py`)

Layers divide the *same* bar differently: each layer's pattern length
is its steps-per-bar, stretched onto the LCM grid (3 against 4 → 12
steps, hits at 0/4/8 vs 0/3/6/9, coinciding only at step 0; 5 against
4 → 20 steps). Coincidence detection (≥2 layers, or all layers),
combined pattern, and ASCII grid with coincidence markers.

### Tempo & groove (`rhythm_forge/tempo.py`)

BPM ↔ ms-per-beat/step for any subdivision, steps-per-bar from a time
signature (4/4 at sixteenths = 16, 6/8 at sixteenths = 12, 7/8 at
eighths = 7), bar duration, swing timing (ratio 0.5 straight → 2/3
triplet → 0.75 hard shuffle; pair starts stay on the straight grid so
swing never drifts), and seeded, bounded humanisation jitter that
never reorders onsets.

### Named rhythm library (`rhythm_forge/library.py`)

Traditional patterns in their standard textbook spellings, eighth-note
grid from the barline (clave patterns span two bars of 4/4 = 16 steps):

| name | pattern |
|---|---|
| tresillo | `x..x..x.` |
| cinquillo | `x.xx.xx.` |
| son-clave-3-2 | `x..x..x...x.x...` |
| son-clave-2-3 | `..x.x...x..x..x.` |
| rumba-clave-3-2 | `x..x...x..x.x...` |
| rumba-clave-2-3 | `..x.x...x..x...x` |
| bossa-nova-clave | `x..x..x...x..x..` |
| aksak-2-2-3 / 2-3-2 / 3-2-2 | `x.x.x..` / `x.x..x.` / `x..x.x.` |
| four-on-the-floor | `x...x...x...x...` (sixteenths) |
| offbeat-hat | `..x...x...x...x.` (sixteenths) |

### WAV rendering (`rhythm_forge/render.py`)

Mono 16-bit PCM WAV via the stdlib `wave` module. Voices are
synthesised from scratch: `click` (2 kHz sine burst, exponential
decay), `kick` (sine pitch-dropping 150→50 Hz), `hat` (differenced
white-noise burst), `snare` (noise + 190 Hz body). Downbeat accent,
swing applied to timing, one voice per polyrhythm layer, and the mix
is peak-normalised to 0.89 so coincident hits never clip.

### Onset analysis (`rhythm_forge/analyze.py`)

`estimate_bpm` from onset times (median inter-onset interval, robust
to a missing hit; octave-folded into 40–240 BPM) and `quantize` to
snap onsets onto a tempo grid with per-onset signed errors plus
mean/max/RMS error in milliseconds.

### CLI (`rhythm_forge/cli.py`)

```console
python3 -m rhythm_forge euclid 3 8 [--rotate N] [--circular]
python3 -m rhythm_forge pattern x..x..x. [--rotate N] [--complement]
                        [--retrograde] [--overlay PATTERN --op or|and|xor]
python3 -m rhythm_forge poly 3,4            # or poly x..x,x.x
python3 -m rhythm_forge library [name]
python3 -m rhythm_forge render (--pattern P | --euclid K,N |
                        --library NAME | --poly LAYERS) --out FILE.wav
                        [--bpm] [--bars] [--steps-per-beat] [--swing] [--voice]
python3 -m rhythm_forge tempo --bpm 132     # or --ms-per-beat 454.5
python3 -m rhythm_forge analyze 0,0.25,0.5,0.75 --steps-per-beat 2
```

## Tests

63 `unittest` tests (no pytest needed), covering known Bjorklund
patterns and the maximal-evenness property, rotation/complement/
overlay-LCM algebra, polyrhythm coincidences, tempo/swing/humanise
math, exact library patterns, WAV round-trip (frames/rate/channels,
non-silent, peak ≤ 0.89), BPM estimation and quantization on synthetic
onsets, and CLI smoke tests:

```console
$ python3 -m unittest discover -s tests -v
Ran 63 tests in 0.66s
OK
```

## Limitations

- Rendering is offline and mono; voices are simple synthesis recipes,
  not sampled drums.
- Swing applies to step pairs on a straight subdivision grid (no
  triplet grids); time signatures must divide evenly into the chosen
  subdivision.
- BPM estimation assumes onsets sit on one subdivision level and is
  ambiguous by octave (folded to 40–240 BPM) — inherent to a bare
  pulse train.
- Library patterns are the standard onset spellings; performance
  accent/microtiming traditions are not encoded.
