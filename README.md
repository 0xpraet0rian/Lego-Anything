# Lego Anything (OrcaSlicer plugin)

Turns any STL or 3MF into a part that clicks onto LEGO or DUPLO. You choose where the studs go on top and where the sockets go underneath. Your model is never altered: studs are added as an extra part and sockets as a negative part, so you can still edit everything in Orca.

Version 0.5.0, for OrcaSlicer 2.5.x. The step-by-step walkthrough is in [GUIDE.md](GUIDE.md).

## Install

1. Open OrcaSlicer, go to the plugin manager and add the file for your system from `dist/` as a local plugin (`lego_anything_win_x86_64.py` on Windows; the Linux and macOS copies are identical but untested).
2. Restart OrcaSlicer. A **Lego Anything** tab appears next to Colour Split.
3. Check the small grey line at the bottom of the left column. It should read `plugin v0.5.0`. An older number or a warning means Orca is still using an old copy.

Orca keeps its own copy of an installed plugin, so repeat the steps after every update.

## What it does

- **Studs** on any upward-facing surface, with a hollow top for DUPLO.
- **Sockets** on any downward-facing surface, in five styles: Brick, Round, Hollow (DUPLO underside), Pocket and Flat.
- **One shared grid** for studs and sockets, so printed parts stack on each other and on real bricks. You can slide the whole grid under the model.
- **Rotate and scale** the model inside the plugin, and a **fit** tool that finds the smallest enlargement for a chosen number of cells.
- **Edge checks**: a connector is offered only where its footprint plus a wall stays inside the model outline. Amber means it fits but is thin or uneven.
- **Ready-made brick sizes**: a list of the common LEGO and DUPLO bricks (1×1 to 4×4). One click puts that block of studs or sockets on the model.
- **Clearance pockets** so a figure wider than its sockets can still sit flat on a baseplate.

## Dimensions and sources

LEGO is well documented. DUPLO is not: LEGO publishes no DUPLO drawings, so those numbers come from measuring a hobbyist model set. Check them against a real brick and edit them in the Dimensions section if you need to.

| | LEGO | DUPLO |
|---|---|---|
| Pitch | 8 mm | 16 mm |
| Stud | 4.8 mm wide, 1.7 mm tall, solid | 9.5 mm wide, 4.6 mm tall, hollow (hole 6.7 mm, 2.3 mm deep) |
| Wall | 1.6 mm preferred | 1.5 mm |
| Roof above socket | 1.0 mm | 1.5 mm |
| Grip clearance | 0.05 mm | 0.08 mm |

LEGO values come from the LEGO.scad source and patent US 3005282 (every stud touches a tube and a side wall; the Brick style copies that).

DUPLO measurements, taken from a hobbyist model set (Printables 340295, which may include print allowance; those files are not part of this repository):

| Feature | Value |
|---|---|
| Cell outline | 15.8 mm per stud |
| Brick body / half brick / tile | 19.15 mm, 14.15 mm with studs / 9.55 mm |
| Outer wall and roof | 1.5 mm |
| Stud | about 9.7 mm at the base, 9.4 mm at the rounded top |
| Tube where four cells meet | 11.6 mm inside, 13.6 mm outside, bottom to roof |
| Grip pads | 1.0 mm wide, 1.75 mm deep, at each stud on the walls |
| Ribs between tube and wall | 1.0 mm thick, starting 4.4 mm above the bottom |

Print a small test tile first and adjust the grip clearance.

## Known limits

- **DUPLO figures and animals are not modelled yet.** The Hollow style copies the underside of a DUPLO brick, which only suits blocky shapes. Real figures and animals attach in a different way, and I found no reliable source that shows how. Until then, use Round or Pocket sockets on a few cells for figures. A photo of a real figure's underside would help to add a proper style.
- Studs and sockets move together on one grid. A single stud cannot be nudged off it, because it would stop lining up with bricks.
- The model needs a reasonably flat, solid base for sockets. Very thin or uneven bases get amber warnings or no connector at all.
- The tests run without Orca. The page has been checked in a browser, and its colours have been tuned for Orca's own page styling from screenshots.

## Samples

`samples/` holds 3MF files built the same way as the plugin output: a LEGO 2x4 and two DUPLO 2x2 tiles. Open one in Orca and the object list shows **Sockets** as a negative part.

## Develop

```
python build.py              # embeds src/page.html into src/plugin.py, writes dist/lego_anything_<os>_<arch>.py (one identical copy per platform)
python tests/test_core.py    # backend tests, no Orca needed
```

Orca Cloud wants the OS and architecture at the end of the file name (`win_x86_64`, `linux_x86_64`, `linux_arm64`, `macosx_arm64`, `macosx_x86_64`), so the build writes one copy per platform.

Source layout: `src/page.html` is the whole interface (WebGL view, 2D editors), `src/plugin.py` is the backend that reads meshes and writes the 3MF.

## License

[PolyForm Noncommercial 1.0.0](LICENSE). Free for personal and other non-commercial use, not for sale or commercial use.

LEGO and DUPLO are trademarks of the LEGO Group. This project is not affiliated with, sponsored by or endorsed by the LEGO Group or the OrcaSlicer project. Use at your own risk.
