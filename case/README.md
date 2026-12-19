# MidiController case (v4: one piece, press fit)

One printed part, no screws. The board is pressed in from the top and rests on a 2 mm ledge.
Six small bumps on the inside of the closed wall then hook over the PCB's top surface. It is not
meant to come out again. Source: `shell.py` (build123d). It reads `../MidiController.kicad_pcb`.

    pip install build123d
    python3 shell.py --export      # rewrites case.step, case.stl

## Files
- `case.stl`: print as is, floor on the bed. No supports needed: the bumps have a 45 deg lead-in.
- `case.step`, `case_with_pcb.step` (with a dummy board) for CAD.

## Key dimensions (parameters at the top of shell.py)
- Case 139.2 x 44.2 x 12.1 mm. The wall is 1.8 mm thick with a 0.3 mm gap to the board, R6.1 corners.
- 2.5 mm floor, 4 mm cavity under the board, 2 mm ledge. The ledge is notched at SW1, R5 and J1,
  and next to C1/C2/C5/Y1. J2 (not fitted) is ignored.
- The rim rises 4 mm above the PCB top. The USB-C window is 13 x 6.9 mm. It is closed above,
  and its bottom is level with the floor (no dip).
- Bumps: 3 on each long side, at x = -45, 0 and 45 mm. Each is 6 mm long and reaches 0.6 mm in,
  so it overlaps the board by 0.3 mm. Its flat underside is 0.1 mm above the PCB top.
  The outside wall has no cuts.
