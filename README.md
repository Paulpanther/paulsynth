# paulsynth

A single-octave USB MIDI controller: 12 mechanical keys (C to B) on a small ATmega32U4 board
with USB-C. It shows up as a class-compliant USB MIDI device, so it works with any DAW or
synth without drivers.

## What's in here

| Path | Contents |
| --- | --- |
| `MidiController.kicad_*` | KiCad schematic and PCB |
| `firmware/` | USB MIDI firmware (`midi/midi.ino`), prebuilt `midi.hex`, build and flash scripts |
| `case/` | 3D-printable case (`case.stl`), STEP files and the build123d source |

## Keys

The board takes **12 soldered (not hot-swap) switches** in a 1u layout. The footprint is the
combined MX/Alps one, so these fit:

- **Cherry MX style switches** and their clones (Gateron, Kailh, Outemu, Akko and so on).
  Both 3-pin (plate mount) and 5-pin (PCB mount) work, since the PCB has holes for the two extra
  plastic pins. There is no plate, so 5-pin switches sit more firmly.
- **Alps style switches** (SKCM/SKCL and clones such as Matias).
- Kailh Choc (low profile) and optical switches do **not** fit.

Use keycaps that match your switch stem (MX cross stem or Alps). Switches and keycaps are not in
the BOM.

Notes are fixed: the keys send C3 to B3 (MIDI notes 48 to 59) on channel 1 with velocity 100.
To change the octave, channel or velocity, edit the constants at the top of
`firmware/midi/midi.ino` and rebuild.

## Building the board

The JLCPCB production files are attached to the
[v1 release](https://github.com/Paulpanther/paulsynth/releases/tag/v1): Gerbers
(`MidiController.zip`), BOM (`bom.csv`) and pick-and-place (`positions.csv`). Order the PCB with
assembly from JLCPCB using those three files. Everything except the switches is surface mount and
listed in the BOM. Then solder the 12 switches yourself.
J2 (the 2x3 ISP header) is optional and not needed for flashing.

## Flashing the firmware

The ATmega32U4 ships with Atmel's DFU bootloader, so flashing only needs a USB cable and
[dfu-programmer](https://dfu-programmer.github.io/):

```bash
brew install dfu-programmer
```

### First flash (new board)

1. Plug the board in over USB.
2. Press **SW1** (the small reset button). The board restarts into the DFU bootloader and shows
   up as `ATm32U4DFU`.
3. Flash the prebuilt firmware (`firmware/midi.hex`, also attached to the release):

```bash
dfu-programmer atmega32u4 erase --force
dfu-programmer atmega32u4 flash firmware/midi.hex
dfu-programmer atmega32u4 launch --no-reset
```

The board now appears as a MIDI device called **MidiController**.

Use `launch --no-reset`. The plain `launch` resets through the watchdog, which can leave the board
stuck in a reset loop until you unplug it. If `launch` hangs, just unplug and replug the board:
it always starts the firmware on power-up.

### Updating (board already runs this firmware)

On macOS, `firmware/flash.sh` does it without touching the button:

```bash
firmware/flash.sh firmware/midi.hex
```

It opens the board's USB serial port at 1200 baud, which makes the firmware jump into the DFU
bootloader, then erases, flashes and starts the new firmware. If the board does not switch to DFU
by itself, press SW1 while the script waits.

On Linux or Windows, press SW1 and use the three `dfu-programmer` commands above.

### Building from source

`firmware/build.sh` compiles the sketch against the Arduino AVR core (Leonardo variant) with
avr-gcc. You need the Arduino AVR core 1.8.7 installed in `~/Library/Arduino15` and the
[MIDIUSB](https://github.com/arduino-libraries/MIDIUSB) library:

```bash
brew tap osx-cross/avr && brew install avr-gcc
firmware/build.sh firmware/midi/midi.ino firmware/midi.hex ~/Documents/Arduino/libraries/MIDIUSB/src
```

The firmware also runs a USB serial port. Open it with any terminal to see key events, or send
`?` to print which keys are held.

### Testing

`firmware/midi_test.py` (macOS, no dependencies) asks you to press each key and checks that the
matching Note On and Note Off arrive:

```bash
python3 firmware/midi_test.py
```

## Case

`case/case.stl` is a one-piece press-fit case. Print it floor down without supports, then press
the assembled board in from the top. See [case/README.md](case/README.md) for dimensions and how
to regenerate it.

## License

MIT, see [LICENSE](LICENSE).
