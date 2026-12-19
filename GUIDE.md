# Lego Anything: user guide

This walks through one model from start to finish. Steps match the numbered sections in the left column of the plugin.

## 1. Load a model

- **From plate** reads the objects already on your Orca plate. If there are several, pick one in the **Object** list.
- **Open file** takes an STL or 3MF. You can also drop a file on the page, or use *Load by file path*.

The model appears in the 3D view. Drag to orbit, right-drag to pan, scroll to zoom. The buttons Iso, Top, Front and Bottom jump to standard views.

## 2. Orient and size

The underside must face the bed, because that is where the sockets go.

- **Turn around**: choose X, Y or Z, then press −90°, +90° or 180°. For any other angle, type it and press **Turn**.
- Faster for odd shapes: choose **Face → down** in the toolbar above the 3D view and click the surface that should lie flat.
- **Scale**: type a factor and press **Apply scale**. The size in mm is shown underneath. A DUPLO cell is 16 mm, so a figure with a 24 mm base usually needs enlarging to fit one.

Turning or scaling clears your picks, so do this first.

## 3. Choose the system

Press **LEGO** or **DUPLO**. Sizes fill in for that system. Open **Dimensions (mm)** to change any of them, for example after measuring a real brick.

## 4. Choose the socket style

| Style | Use it for |
|---|---|
| Brick | Tubes and walls like a real brick; the strongest clutch. Needs a wide, flat underside. |
| Round | One round hole per stud. Works on small or curved bases. |
| Hollow | DUPLO-brick underside: thin walls, tubes at the corners, grip pads. Blocky models only. |
| Pocket | A plain open cavity. Simple and forgiving. |
| Flat | No sockets, studs only. |

DUPLO selects Hollow automatically.

## 5. Place studs and sockets

Green dots mark cells where a connector fits, amber where it fits but is thin or uneven, grey where it is too close to the edge.

**By clicking** (mouse tool **Place**):
- In the 3D view, click an upward-facing surface for a stud. To add a socket, orbit under the model and click a downward-facing surface.
- In the **Top · studs** and **Bottom · sockets** tabs you can click or drag across many cells. Click a placed one again to remove it.

**By buttons:**
- **Fill all valid** selects every cell where a connector fits in the current view.
- **Hollow the underside** selects every valid cell under the model and applies the socket style in one click.
- **Clear** removes the studs or sockets of the current view.

**Pockets for baseplate studs under the model** (on by default) cuts a round pocket wherever your model reaches below another stud of a baseplate. They show in orange. Leave it on for figures with a wide base.

**Fit the model to a number of cells** (collapsed section) does the sizing for you. Type the number of cells, for example 2, and it searches enlargements from ×1.0 to ×4.0 for the smallest one that fits, then hollows them.

## 6. Move what you placed

Everything you placed sits on one grid. To slide it over the model:

- Press the arrows. The box beside them sets the step in mm.
- Type a position in the two **Position X, Y** boxes.
- Or switch **Mouse tool** to **Move** (also in the toolbar above the 3D view) and drag in the view.
- **Center on model** resets the grid to the middle.

A connector that slides off the model or too near its edge is dropped for the moment and comes back when you slide it back.

## 7. Build

Press **Build and send to OrcaSlicer**. A copy of the model arrives in Orca with three parts:

- **Model**: your original mesh, untouched.
- **Studs**: the studs, an ordinary part. DUPLO studs are hollow through a small negative cut.
- **Sockets**: the sockets and pockets, a negative part that Orca subtracts when slicing.

Orca asks how to open it. Choose **Open as project** for a fresh plate, or **Import geometry only** to add it to the current one.

## Ready-made brick sizes

The last section of the sidebar is a collapsible box (click its title to open it). It lists the common bricks for the chosen system: LEGO 1×1 up to 4×4, DUPLO 1×2 up to 4×4. Each row shows the real footprint in mm (cells × pitch − 0.2) and the stud count.

- **Studs** puts that block of studs on the top of the model, centred on it.
- **Bottom** puts the matching sockets underneath, in the current socket style.
- **Turn the block 90°** swaps the two sides first.

Cells that lie outside the model outline or too near its edge are skipped, and a message tells you how many fit. Then slide the grid (section 6) or scale the model. Standard heights are shown under the list: LEGO brick 9.6 mm and plate 3.2 mm, DUPLO brick 19.15 mm and half brick 9.55 mm.

## Tips

- Print a small test tile in the same material first. If it is too tight or too loose, change **Grip clearance** in the Dimensions section.
- If a cell turns amber, check it in the 3D view from below. A thin base wall can break through.
- A figure with thin feet may only take one or two round sockets. That is normal.

## Troubleshooting

| Problem | Fix |
|---|---|
| Version line shows an old number | Orca is using an old copy. Reinstall the file from `dist/` for your system and restart. |
| "Backend did not answer" | The plugin is not installed or failed to load. Reinstall and restart. |
| No cells appear | The model is too small for the pitch. Scale it up or switch to LEGO. |
| Colours look wrong | Send a screenshot; Orca restyles some page elements and they can be pinned. |
| Sockets missing in Orca | Open the object list: **Sockets** should show as a negative part. It only appears in the list, not as solid geometry. |
