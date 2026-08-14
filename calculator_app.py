"""
SW Project Rating Calculator
============================

A desktop tool that scores the complexity of a fiber-network project on a
0-10 scale, based on:

    * the region the work takes place in,
    * the planned duct configuration,
    * the network (cable) types involved,
    * the variety of network families combined in one project.

The Flanders region map is drawn as vector geometry on a Canvas, so the
only files the app looks for are the company logo and the example duct
plans. Both are optional and are searched for next to the script, in the
working directory, and inside a PyInstaller bundle.

Run with:  python app.py
"""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from collections import Counter
from dataclasses import dataclass
from tkinter import messagebox
from typing import Callable, Dict, List, Optional, Sequence, Tuple

APP_TITLE = "SW Project Rating Calculator"
APP_SUBTITLE = "Assess the complexity of a fiber network project"
COMPANY = "Wyre"
COMPANY_LOCATION = "Mechelen"


# ============================================================================
# Theme
# ============================================================================

class Palette:
    """Central colour definitions, built around the Wyre brand green."""

    # Wyre corporate colours
    BRAND = "#038666"
    BRAND_DARK = "#02785C"
    BRAND_SOFT = "#E6F4F0"

    BG = "#EEF2F5"
    CARD = "#FFFFFF"
    SURFACE = "#F7FAF9"
    SURFACE_ALT = "#F1F5F4"
    BORDER = "#E2E8E6"

    PRIMARY = BRAND
    PRIMARY_DARK = BRAND_DARK
    ACCENT = "#0E7490"

    SUCCESS = BRAND
    SUCCESS_DARK = BRAND_DARK
    WARNING = "#F59E0B"
    ORANGE = "#EA580C"
    DANGER = "#DC2626"
    DANGER_SOFT = "#FEE2E2"

    TEXT = "#1F2937"
    MUTED = "#6B7280"
    FAINT = "#9CA3AF"

    # Map colours
    LAND = "#F3F7F5"
    LAND_HOVER = "#DCEDE7"
    LAND_SELECTED = "#BCE0D3"
    REGION_LINE = "#64748B"   # borders between regions
    COASTLINE = "#1E293B"     # outer border of Flanders
    MARKER = "#475569"


class Font:
    """Font definitions (family kept in one place for easy re-branding)."""

    FAMILY = "Segoe UI"

    TITLE = (FAMILY, 22, "bold")
    HEADING = (FAMILY, 15, "bold")
    SUBHEADING = (FAMILY, 12, "bold")
    BODY = (FAMILY, 10)
    BODY_BOLD = (FAMILY, 10, "bold")
    SMALL = (FAMILY, 9)
    SMALL_BOLD = (FAMILY, 9, "bold")
    TINY = (FAMILY, 8)
    DISPLAY = (FAMILY, 36, "bold")
    MAP_LABEL = (FAMILY, 8, "bold")


# ============================================================================
# Domain configuration
# ============================================================================

@dataclass(frozen=True)
class NetworkType:
    """A selectable cable / network type and everything the UI needs for it."""

    name: str
    value: float
    group: str
    color: str
    info: str


NETWORK_TYPES: Tuple[NetworkType, ...] = (
    NetworkType(
        name="Drop (1service)",
        value=1.0,
        group="Drop/HFC",
        color="#DBEAFE",
        info="""DROP CABLE

Network description:
A drop cable starts at a Point of Connection (POC) or a manhole and runs
toward an end connection, such as:
  - A residential customer
  - A business customer
  - Another individual service location

Typical cable:
  - 2 x 06 microcable

Cable identification in Marlin:
  - The cable name starts with "P".
  - Example: P 02 K A 28C 08 020125
  - "K" indicates a cable (Kabel).
  - "02/0125" is the connection number of a specific location.

Manhole identification:
  - The manhole name starts with "P".
  - Example: P 02 P A 28C Vi 04
  - "P" indicates a manhole (Put).
""",
    ),
    NetworkType(
        name="HFC/Access",
        value=2.5,
        group="Drop/HFC",
        color="#FDE68A",
        info="""HFC / ACCESS NETWORK

HFC network description:
The HFC, or tertiary, network is a redundant looped network built around a
POT/HE location. Each POT/HE consists of several loops extending in
different directions throughout the surrounding area.

Typical infrastructure:
  - HDPE 50 mm duct, black/grey
  - Average manhole-to-manhole distance: 750 m
  - Default manhole type: concrete
  - Main tertiary cable: 192u

HFC cable identification in Marlin:
  - The cable name starts with "H".
  - Example: H 02 K A 03 04
  - "K" indicates a cable (Kabel).

HFC manhole identification:
  - The manhole name starts with "H".
  - Example: H 43 P A 06 00 Ti 62
  - "P" indicates a manhole (Put).

Access network description:
The access network starts from the tertiary network and extends toward
aggregation points and end locations, such as:
  - POP Level 3 locations and FTTH POP cabinets
  - Optical nodes
  - Business customers
  - RAN locations
  - Other network aggregation points
""",
    ),
    NetworkType(
        name="WODF",
        value=3.0,
        group="WODF",
        color="#DCFCE7",
        info="""WODF - WYRE OPEN DARK FIBER

Network description:
The Wyre Open Dark Fiber (WODF) network was previously known as the Fluvius
Backbone. The network combines the historical ex-Eandis and ex-Infrax fiber
networks.

Ex-Infrax network:
  - Primarily located in Limburg
  - Consists of multiple loops
  - Generally follows routes similar to the Wyre backbone

Ex-Eandis network:
  - Located in the western part of Flanders, excluding Limburg
  - Consists mainly of point-to-point connections

Network arrangement:
The network was contributed to Wyre. Fluvius holds an emphyteutic lease
(erfpacht) for the fibers used by Fluvius.

Typical infrastructure:
  - 2 x DB7 ducts, black/red; or
  - HDPE ducts, black/red
  - Average manhole-to-manhole distance: 750 m

Typical fiber cables:
  - Main network: 192uF
  - Connection network: 12uF

Exception:
For Fluvius or ELIA sites (ITOT), the connection network typically uses a
72uF cable.
""",
    ),
    NetworkType(
        name="UPC",
        value=4.0,
        group="Drop/HFC",
        color="#CFFAFE",
        info="""UPC NETWORK

Network description:
The UPC network represents existing cable-network infrastructure associated
with UPC systems.

Identification:
  - Verify the cable route and connection points in the available network
    documentation.
  - Check whether the cable is connected to existing HFC or access-network
    infrastructure.
  - Confirm the cable name, duct route, and termination point before
    completing the rating.

Complexity considerations:
  - Existing infrastructure condition
  - Cable-route dependencies
  - Coordination with HFC or access-network elements
  - Required changes to existing ducts, manholes, or connection points
""",
    ),
    NetworkType(
        name="BB",
        value=4.5,
        group="BB",
        color="#E9D5FF",
        info="""BACKBONE / CORE NETWORK (BB)

Network description:
The backbone, or core network, connects POT locations - including Switch
Offices and Head Ends - using a redundant ring topology.

Typical infrastructure:
  - 2 x HDPE 50 mm ducts, black/orange, for each cable
  - Average manhole-to-manhole distance: 1,500 m
  - Default manhole type: concrete

Typical cable:
  - Core cable: 144F standard fiber cable
  - The backbone cable is always a traditional cable.
  - Possible cable configurations include 12 x 12, 10 x 12, and other
    applicable combinations.

Cable identification in Marlin:
  - The cable name starts with "B".
  - Example: B 02 K A 02B 1
  - "K" indicates a cable (Kabel).

Backbone manhole identification:
  - The manhole name starts with "B".
  - Example: B 02 P A 02B 26
  - "P" indicates a manhole (Put).
""",
    ),
    NetworkType(
        name="MRO",
        value=3.2,
        group="MRO",
        color="#FECACA",
        info="""MRO

Identification:
  - Multi Residential Outlet network.
  - Typically used for apartment blocks and multi-dwelling buildings.
  - Several customer connections are served from the same infrastructure.
  - Often requires coordination with building facilities.

Typical use:
Apartment buildings and shared residential environments.

Complexity indicators:
  - Multiple end-users.
  - Shared infrastructure.
  - Additional internal routing.
""",
    ),
    NetworkType(
        name="MRO Behind Cab",
        value=12.0,
        group="MRO",
        color="#FDBA74",
        info="""MRO BEHIND CABINET

Identification:
  - MRO connection installed behind an existing street cabinet.
  - Requires additional routing from the cabinet to the building.
  - Usually involves longer cable paths.
  - Additional network dependencies must be considered.

Typical use:
Extension of MRO services from existing cabinet locations.

Complexity indicators:
  - Increased planning effort.
  - More complex cable tracing.
  - Additional coordination and documentation.
""",
    ),
)

NETWORKS_BY_NAME: Dict[str, NetworkType] = {n.name: n for n in NETWORK_TYPES}


@dataclass(frozen=True)
class DuctOption:
    """A planned duct configuration.

    ``min_cables`` encodes the consistency rule: a project cannot be planned
    in more directions than it has cables (one cable cannot run in two
    directions, two cables cannot fill three).
    """

    name: str
    value: float
    min_cables: int
    description: str
    example_files: Tuple[str, ...]


EXAMPLES_DIRECTORY = "examples"


def example_candidates(*names: str) -> Tuple[str, ...]:
    """Look for an example plan in the examples folder first, then beside
    the script, so the files work under either their new or original name."""
    candidates: List[str] = []
    for name in names:
        candidates.append(f"{EXAMPLES_DIRECTORY}/{name}")
    candidates.extend(names)
    return tuple(candidates)


DUCT_OPTIONS: Tuple[DuctOption, ...] = (
    DuctOption(
        "1 Direction",
        0.0,
        1,
        "All new ducts follow a single trajectory.",
        example_files=example_candidates("1_direction.pdf", "one_direction.pdf"),
    ),
    DuctOption(
        "2 Directions",
        1.0,
        2,
        "New ducts split over two trajectories.",
        example_files=example_candidates("2_directions.pdf", "two_directions.pdf"),
    ),
    DuctOption(
        "3+ Directions",
        2.0,
        3,
        "New ducts split over three or more trajectories.",
        example_files=example_candidates(
            "3plus_directions.pdf", "three_direction.pdf", "three_directions.pdf"
        ),
    ),
)

DUCTS_BY_NAME: Dict[str, DuctOption] = {d.name: d for d in DUCT_OPTIONS}


@dataclass(frozen=True)
class Region:
    """A selectable region.

    ``lat``/``lon`` place the city marker and decide the shape of the
    region's territory on the map; the region's name is then drawn in the
    centre of that territory. Regions with ``on_map = False`` (Wallonia)
    are offered as a separate option next to the map.
    """

    name: str
    value: float
    lat: float
    lon: float
    on_map: bool = True
    note: str = ""


REGIONS: Tuple[Region, ...] = (
    Region("Brugge", 0.0, 51.209, 3.224),
    Region("Ieper", 0.0, 50.851, 2.885),
    Region("Kortrijk", 0.0, 50.828, 3.265),
    Region("Gent", 0.5, 51.054, 3.717),
    Region("Sint-Niklaas", 0.0, 51.165, 4.144),
    Region("Aalst", 0.3, 50.938, 4.040),
    Region("Antwerp", 0.7, 51.220, 4.402),
    Region("Mechelen", 0.0, 51.028, 4.480),
    Region("Herentals", 0.0, 51.176, 4.832),
    Region("Turnhout", 0.2, 51.322, 4.945),
    Region("Leuven", 0.4, 50.879, 4.701),
    Region("Brussels", 0.9, 50.851, 4.352),
    Region("Hasselt", 0.2, 50.930, 5.338),
    Region("Genk", 0.2, 50.965, 5.501),
    Region(
        "Wallonia",
        0.9,
        50.300,
        4.900,
        on_map=False,
        note="Project located outside Flanders",
    ),
)

REGIONS_BY_NAME: Dict[str, Region] = {r.name: r for r in REGIONS}
MAP_REGIONS: Tuple[Region, ...] = tuple(r for r in REGIONS if r.on_map)
OFF_MAP_REGIONS: Tuple[Region, ...] = tuple(r for r in REGIONS if not r.on_map)

# The first cable of a type counts fully; every extra cable of the same type
# adds half of its value.
ADDITIONAL_CABLE_FACTOR = 0.5

# Extra weight when HFC/Access cables sit in different loops.
HFC_DIFFERENT_LOOP_PENALTY = 2.0

# Weight for combining several network families in one project.
# NOTE: the 2-family value comes from the original rating sheet. It is two
# orders of magnitude below the 3-family value; verify with the business
# owner whether 0.4 was intended.
VARIETY_SCORES: Dict[int, float] = {0: 0.0, 1: 0.0, 2: 0.04}
VARIETY_SCORE_MANY = 2.0

# Upper bound (inclusive) of each difficulty category.
CATEGORIES: Tuple[Tuple[float, str], ...] = (
    (1.0, "Very Easy"),
    (2.0, "Easy"),
    (3.0, "Easy+"),
    (4.0, "Moderate"),
    (5.0, "Moderate+"),
    (6.0, "Challenging"),
    (7.0, "Difficult"),
    (8.0, "Very Difficult"),
    (9.0, "Highly Complex"),
)
CATEGORY_MAX = "Exceptional Complexity"


# ============================================================================
# Rating logic (pure functions - no Tkinter, easy to unit test)
# ============================================================================

@dataclass(frozen=True)
class Rating:
    """The full outcome of one calculation, including its breakdown."""

    counts: Counter
    region: Region
    duct: DuctOption
    network_score: float
    variety_score: float
    duct_score: float
    region_score: float
    loop_score: float

    @property
    def raw_score(self) -> float:
        return (
            self.network_score
            + self.variety_score
            + self.duct_score
            + self.region_score
            + self.loop_score
        )

    @property
    def value(self) -> float:
        """Raw score compressed onto a 0-10 scale."""
        return 10.0 * math.tanh(self.raw_score / 10.0)

    @property
    def category(self) -> str:
        return category_for(self.value)

    @property
    def color(self) -> str:
        if self.value <= 3.0:
            return Palette.SUCCESS
        if self.value <= 6.0:
            return Palette.WARNING
        if self.value <= 8.0:
            return Palette.ORANGE
        return Palette.DANGER


def category_for(value: float) -> str:
    """Map a 0-10 rating onto its human-readable category."""
    for upper_bound, label in CATEGORIES:
        if value <= upper_bound:
            return label
    return CATEGORY_MAX


def network_score(counts: Counter) -> float:
    """Total cable weight: full value for the first cable of each type,
    ``ADDITIONAL_CABLE_FACTOR`` of the value for each additional one."""
    total = 0.0
    for name, quantity in counts.items():
        value = NETWORKS_BY_NAME[name].value
        total += value
        if quantity > 1:
            total += (quantity - 1) * value * ADDITIONAL_CABLE_FACTOR
    return total


def variety_score(selected: Sequence[str]) -> float:
    """Weight for mixing different network families in a single project."""
    families = {NETWORKS_BY_NAME[name].group for name in selected}
    return VARIETY_SCORES.get(len(families), VARIETY_SCORE_MANY)


def build_rating(
    selected: Sequence[str],
    region: Region,
    duct: DuctOption,
    loop_score: float,
) -> Rating:
    counts = Counter(selected)
    return Rating(
        counts=counts,
        region=region,
        duct=duct,
        network_score=network_score(counts),
        variety_score=variety_score(selected),
        duct_score=duct.value,
        region_score=region.value,
        loop_score=loop_score,
    )


# ============================================================================
# Map geometry (simplified Flanders outline, WGS84 degrees as (lat, lon))
# ============================================================================

# The language border, west to east. It forms the southern edge of Flanders.
LANGUAGE_BORDER: Tuple[Tuple[float, float], ...] = (
    (50.75, 3.13), (50.76, 3.35), (50.75, 3.60), (50.78, 3.90),
    (50.74, 4.10), (50.72, 4.28), (50.73, 4.50), (50.72, 4.75),
    (50.75, 5.08), (50.72, 5.35), (50.74, 5.60), (50.75, 5.79),
)

# National border north of the language border (west end -> east end).
NORTH_ARC: Tuple[Tuple[float, float], ...] = (
    (50.79, 2.87), (50.94, 2.60), (51.09, 2.55), (51.23, 2.92),
    (51.34, 3.28), (51.29, 3.38), (51.24, 3.58), (51.21, 3.79),
    (51.27, 4.05), (51.38, 4.24), (51.50, 4.53), (51.45, 4.85),
    (51.43, 5.03), (51.30, 5.14), (51.26, 5.55), (51.19, 5.79),
    (51.10, 5.83), (50.97, 5.90), (50.85, 5.69),
)

FLANDERS_POLYGON = (
    (LANGUAGE_BORDER[0],) + NORTH_ARC + (LANGUAGE_BORDER[-1],)
    + tuple(reversed(LANGUAGE_BORDER[1:-1]))
)


Point = Tuple[float, float]


def clip_to_half_plane(polygon: Sequence[Point], site: Point, other: Point) -> List[Point]:
    """Sutherland-Hodgman clip: keep the part of ``polygon`` that lies closer
    to ``site`` than to ``other``, i.e. on this side of their bisector."""
    mid_x = (site[0] + other[0]) / 2.0
    mid_y = (site[1] + other[1]) / 2.0
    dx = other[0] - site[0]
    dy = other[1] - site[1]

    def side(point: Point) -> float:
        """Negative on the ``site`` side of the bisector, positive beyond."""
        return (point[0] - mid_x) * dx + (point[1] - mid_y) * dy

    clipped: List[Point] = []
    count = len(polygon)
    for index in range(count):
        current = polygon[index]
        following = polygon[(index + 1) % count]
        here = side(current)
        there = side(following)

        if here <= 0:
            clipped.append(current)

        if (here < 0 < there) or (there < 0 < here):
            t = here / (here - there)
            clipped.append(
                (
                    current[0] + t * (following[0] - current[0]),
                    current[1] + t * (following[1] - current[1]),
                )
            )

    return clipped


def polygon_centroid(polygon: Sequence[Point]) -> Point:
    """Area-weighted centre of a polygon, used to place a region's name in
    the middle of its territory rather than next to its city marker.

    Falls back to the average of the corners for degenerate shapes.
    """
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    count = len(polygon)

    for index in range(count):
        x0, y0 = polygon[index]
        x1, y1 = polygon[(index + 1) % count]
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross

    if abs(area2) < 1e-9:
        return (
            sum(p[0] for p in polygon) / count,
            sum(p[1] for p in polygon) / count,
        )

    return cx / (3.0 * area2), cy / (3.0 * area2)


def region_cells(
    boundary: Sequence[Point], sites: Sequence[Tuple[str, Point]]
) -> Dict[str, List[Point]]:
    """Split ``boundary`` into one territory per site.

    Each territory holds the area closer to its own city than to any other
    (a Voronoi partition clipped to the outline). That makes the drawn
    borders agree exactly with the click behaviour: wherever the user
    clicks, the region they land in is the one whose city is nearest.
    """
    cells: Dict[str, List[Point]] = {}

    for name, site in sites:
        cell: List[Point] = list(boundary)
        for other_name, other_site in sites:
            if other_name == name:
                continue
            cell = clip_to_half_plane(cell, site, other_site)
            if len(cell) < 3:
                break
        cells[name] = cell

    return cells


class Projection:
    """Equirectangular lat/lon -> canvas projection, fitted to a box."""

    def __init__(
        self,
        points: Sequence[Tuple[float, float]],
        width: int,
        height: int,
        padding: int = 24,
    ) -> None:
        lats = [p[0] for p in points]
        lons = [p[1] for p in points]

        self.lat_min, self.lat_max = min(lats), max(lats)
        self.lon_min, self.lon_max = min(lons), max(lons)

        # Longitude degrees shrink toward the poles; correct so the outline
        # keeps its real proportions.
        self.kx = math.cos(math.radians((self.lat_min + self.lat_max) / 2.0))

        span_x = (self.lon_max - self.lon_min) * self.kx
        span_y = self.lat_max - self.lat_min

        usable_w = width - 2 * padding
        usable_h = height - 2 * padding
        self.scale = min(usable_w / span_x, usable_h / span_y)

        self.offset_x = padding + (usable_w - span_x * self.scale) / 2.0
        self.offset_y = padding + (usable_h - span_y * self.scale) / 2.0

    def __call__(self, lat: float, lon: float) -> Tuple[float, float]:
        x = self.offset_x + (lon - self.lon_min) * self.kx * self.scale
        y = self.offset_y + (self.lat_max - lat) * self.scale
        return x, y

    def flatten(self, points: Sequence[Tuple[float, float]]) -> List[float]:
        """Project a point list into the flat [x0, y0, x1, y1, ...] form
        that Canvas polygon/line items expect."""
        coords: List[float] = []
        for lat, lon in points:
            x, y = self(lat, lon)
            coords.extend((x, y))
        return coords


# ============================================================================
# Company branding
# ============================================================================

# Candidate logo files, in order of preference. "wyre_logo.png" is the
# trimmed wordmark; "logo.png" is the full Wyre banner, which is cropped
# down to the wordmark on load.
LOGO_FILENAMES = ("wyre_logo.png", "logo.png")

# Bounds of the wordmark inside the full-size banner.
LOGO_CROP = (295, 175, 905, 425)


def asset_roots() -> List[str]:
    """Directories an asset may live in, most specific first.

    Covers running the script in place, running a copy of it from another
    folder, and running a PyInstaller build.
    """
    roots: List[str] = []

    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        roots.append(bundle)

    roots.append(os.path.dirname(os.path.abspath(__file__)))
    roots.append(os.getcwd())

    unique: List[str] = []
    seen = set()
    for root in roots:
        key = os.path.normcase(os.path.abspath(root))
        if key not in seen:
            seen.add(key)
            unique.append(root)
    return unique


def find_asset(*relative_paths: str) -> Optional[str]:
    """Return the first of ``relative_paths`` that exists in any asset root,
    or ``None`` when the file cannot be found anywhere.

    Accepts several candidate names so the app still works if a file keeps
    its original name or sits beside the script instead of in a subfolder.
    """
    for root in asset_roots():
        for relative in relative_paths:
            candidate = os.path.join(root, *relative.split("/"))
            if os.path.exists(candidate):
                return candidate
    return None


def open_in_default_viewer(path: str) -> bool:
    """Hand a file to the operating system. Returns False if it could not
    be opened, so the caller can tell the user instead of failing silently.
    """
    if not os.path.exists(path):
        return False
    try:
        os.startfile(path)  # Windows-only, which is the deployment target
        return True
    except OSError:
        return False


def load_logo(master: tk.Misc, height: int = 50) -> Optional[tk.PhotoImage]:
    """Load the Wyre logo scaled to roughly ``height`` pixels, or return
    ``None`` if the file is missing.

    Uses Tk's native PNG support, so the app needs no imaging library. A
    banner-style file is cropped down to the wordmark first; a file that is
    already just the wordmark is used as-is. The caller must keep a
    reference to the returned image or Tk will garbage collect it and show
    an empty box.
    """
    path = find_asset(*LOGO_FILENAMES)
    if path is None:
        return None

    try:
        image = tk.PhotoImage(master=master, file=path)

        left, top, right, bottom = LOGO_CROP
        if image.width() >= right and image.height() >= bottom:
            cropped = tk.PhotoImage(master=master, width=right - left, height=bottom - top)
            cropped.tk.call(cropped, "copy", image, "-from", left, top, right, bottom)
            image = cropped

        # Tk can only scale by whole numbers, so pick the closest step.
        factor = max(1, round(image.height() / float(height)))
        if factor > 1:
            image = image.subsample(factor, factor)
        return image
    except tk.TclError:
        return None


def build_logo(parent: tk.Misc, bg: str, height: int = 50) -> tk.Widget:
    """A logo widget that degrades to a text wordmark when the image is
    unavailable, so the app never fails to start over a missing asset."""
    image = load_logo(parent, height)
    if image is not None:
        label = tk.Label(parent, image=image, bg=bg, borderwidth=0)
        label.image = image  # keep the reference alive
        return label

    return tk.Label(
        parent,
        text=COMPANY.lower(),
        font=(Font.FAMILY, 20, "bold"),
        bg=bg,
        fg=Palette.BRAND,
    )


# ============================================================================
# Reusable widgets
# ============================================================================

def rounded_rect_points(
    x0: float, y0: float, x1: float, y1: float, radius: float, steps: int = 8
) -> List[float]:
    """Return polygon coordinates for a rectangle with rounded corners."""
    radius = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
    corners = (
        (x1 - radius, y0 + radius, -90.0),  # top-right
        (x1 - radius, y1 - radius, 0.0),    # bottom-right
        (x0 + radius, y1 - radius, 90.0),   # bottom-left
        (x0 + radius, y0 + radius, 180.0),  # top-left
    )

    points: List[float] = []
    for cx, cy, start_angle in corners:
        for step in range(steps + 1):
            angle = math.radians(start_angle + step * (90.0 / steps))
            points.extend((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


class RoundedButton(tk.Canvas):
    """A flat, rounded push button drawn on a Canvas.

    Tkinter's native button cannot be given rounded corners on Windows, so
    the shape is drawn manually. Events are bound to the widget itself
    rather than to individual canvas items, so the whole surface is
    clickable.
    """

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]],
        width: int = 170,
        height: int = 48,
        radius: int = 10,
        button_color: str = Palette.SUCCESS,
        hover_color: str = Palette.SUCCESS_DARK,
        text_color: str = "white",
        surrounding_color: str = Palette.CARD,
        font: Tuple = Font.BODY_BOLD,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=surrounding_color,
            highlightthickness=0,
            borderwidth=0,
            cursor="hand2",
        )

        self.command = command
        self.button_color = button_color
        self.hover_color = hover_color

        self.shape = self.create_polygon(
            rounded_rect_points(1, 1, width - 1, height - 1, radius),
            fill=button_color,
            outline="",
        )
        self.label = self.create_text(
            width / 2,
            height / 2,
            text=text,
            fill=text_color,
            font=font,
        )

        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_click(self, _event: Optional[tk.Event] = None) -> None:
        if self.command is not None:
            self.command()

    def _on_enter(self, _event: Optional[tk.Event] = None) -> None:
        self.itemconfig(self.shape, fill=self.hover_color)

    def _on_leave(self, _event: Optional[tk.Event] = None) -> None:
        self.itemconfig(self.shape, fill=self.button_color)

    def set_text(self, text: str) -> None:
        self.itemconfig(self.label, text=text)


def flat_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    bg: str = Palette.SURFACE_ALT,
    fg: str = Palette.TEXT,
    active_bg: str = Palette.BORDER,
    font: Tuple = Font.BODY,
    padx: int = 14,
    pady: int = 7,
    width: Optional[int] = None,
) -> tk.Button:
    """A borderless Tk button with consistent styling."""
    kwargs = {}
    if width is not None:
        kwargs["width"] = width
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=fg,
        relief="flat",
        borderwidth=0,
        highlightthickness=0,
        font=font,
        padx=padx,
        pady=pady,
        cursor="hand2",
        **kwargs,
    )


class SelectableCard(tk.Frame):
    """A large click-target card with a title and an explanatory line.

    Used wherever the user picks one option out of a short list, so the
    duct, loop and Wallonia choices all look and behave the same.
    """

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        subtitle: str,
        on_click: Callable[[], None],
        on_activate: Optional[Callable[[], None]] = None,
        info_command: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(
            parent,
            bg=Palette.CARD,
            padx=16,
            pady=12,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=Palette.BORDER,
        )

        self._on_click = on_click
        self._on_activate = on_activate
        self._selected = False

        self.marker = tk.Label(
            self, text="○", font=(Font.FAMILY, 13), bg=Palette.CARD, fg=Palette.FAINT
        )
        self.marker.pack(side="left", padx=(0, 12))

        # Packed before the body so it keeps the right-hand edge.
        self.info_button: Optional[tk.Button] = None
        if info_command is not None:
            self.info_button = tk.Button(
                self,
                text="ⓘ",
                font=Font.BODY_BOLD,
                bg=Palette.CARD,
                fg=Palette.PRIMARY,
                activebackground=Palette.CARD,
                activeforeground=Palette.PRIMARY_DARK,
                relief="flat",
                borderwidth=0,
                highlightthickness=0,
                width=2,
                cursor="hand2",
                command=info_command,
            )
            self.info_button.pack(side="right", padx=(10, 0))

        body = tk.Frame(self, bg=Palette.CARD)
        body.pack(side="left", fill="x", expand=True)

        self.title_label = tk.Label(
            body, text=title, font=Font.BODY_BOLD, bg=Palette.CARD,
            fg=Palette.TEXT, anchor="w",
        )
        self.title_label.pack(fill="x")

        self.subtitle_label = tk.Label(
            body, text=subtitle, font=Font.SMALL, bg=Palette.CARD,
            fg=Palette.MUTED, anchor="w",
        )
        self.subtitle_label.pack(fill="x")

        # The info button is recoloured with the card but must not select it.
        self._widgets = (self, body, self.marker, self.title_label, self.subtitle_label)
        self._painted = self._widgets + (
            (self.info_button,) if self.info_button is not None else ()
        )

        for widget in self._widgets:
            widget.bind("<Button-1>", self._clicked)
            widget.bind("<Double-Button-1>", self._activated)
            widget.bind("<Enter>", self._entered)
            widget.bind("<Leave>", self._left)

    def _clicked(self, _event: tk.Event) -> None:
        self._on_click()

    def _activated(self, _event: tk.Event) -> None:
        self._on_click()
        if self._on_activate is not None:
            self._on_activate()

    def _entered(self, _event: tk.Event) -> None:
        if not self._selected:
            self._paint(Palette.SURFACE_ALT, Palette.MUTED, "○")

    def _left(self, _event: tk.Event) -> None:
        if not self._selected:
            self._paint(Palette.CARD, Palette.FAINT, "○")

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        if selected:
            self._paint(Palette.BRAND_SOFT, Palette.BRAND, "◉")
        else:
            self._paint(Palette.CARD, Palette.FAINT, "○")

    def _paint(self, bg: str, marker_fg: str, marker_text: str) -> None:
        for widget in self._painted:
            widget.configure(bg=bg)
        if self.info_button is not None:
            self.info_button.configure(activebackground=bg)
        self.configure(
            highlightbackground=Palette.BRAND if self._selected else Palette.BORDER
        )
        self.marker.configure(fg=marker_fg, text=marker_text)
        self.title_label.configure(
            fg=Palette.BRAND_DARK if self._selected else Palette.TEXT
        )


# ============================================================================
# Flanders map widget
# ============================================================================

class FlandersMap(tk.Canvas):
    """An interactive, click-to-select map of the Flemish service regions.

    Clicking anywhere on the map selects the nearest city region, so the
    user never has to hit a small dot exactly. Wallonia is not on the map;
    it is offered as a separate option by :class:`RegionDialog`.
    """

    BACKGROUND_CLICK_LIMIT = 70

    def __init__(
        self,
        parent: tk.Misc,
        on_select: Callable[[Region], None],
        on_hover: Callable[[Optional[Region]], None],
        on_activate: Optional[Callable[[Region], None]] = None,
        width: int = 700,
        height: int = 360,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=Palette.CARD,
            highlightthickness=1,
            highlightbackground=Palette.BORDER,
        )

        self._on_select = on_select
        self._on_hover = on_hover
        self._on_activate = on_activate
        self._selected: Optional[str] = None
        self._hovered: Optional[str] = None

        self.projection = Projection(FLANDERS_POLYGON, width, height, padding=40)
        self._points: Dict[str, Tuple[float, float]] = {}
        self._centroids: Dict[str, Tuple[float, float]] = {}
        self._cells: Dict[str, int] = {}
        self._labels: Dict[str, int] = {}

        for region in MAP_REGIONS:
            self._points[region.name] = self.projection(region.lat, region.lon)

        self._draw_regions()
        self._draw_labels()
        self._bind_events()

    # -- drawing ----------------------------------------------------------

    def _draw_regions(self) -> None:
        """Draw one clickable territory per region, then the outer border."""
        outline = [self.projection(lat, lon) for lat, lon in FLANDERS_POLYGON]
        sites = [(region.name, self._points[region.name]) for region in MAP_REGIONS]

        for name, cell in region_cells(outline, sites).items():
            if len(cell) < 3:
                continue
            self._centroids[name] = polygon_centroid(cell)
            coordinates: List[float] = []
            for x, y in cell:
                coordinates.extend((x, y))
            self._cells[name] = self.create_polygon(
                coordinates,
                fill=Palette.LAND,
                outline=Palette.REGION_LINE,
                width=1.4,
                tags=(self._tag(name),),
            )

        # Unfilled, so it outlines the country without swallowing clicks.
        self.flanders = self.create_polygon(
            self.projection.flatten(FLANDERS_POLYGON),
            fill="",
            outline=Palette.COASTLINE,
            width=2.6,
            tags=("outline",),
        )

    def _draw_labels(self) -> None:
        for region in MAP_REGIONS:
            tag = self._tag(region.name)
            self._labels[region.name] = self.create_text(
                *self._label_position(region),
                text=region.name,
                font=Font.MAP_LABEL,
                fill=Palette.TEXT,
                anchor="center",
                tags=(tag,),
            )

    def _label_position(self, region: Region) -> Tuple[float, float]:
        """Centre the name in its own territory, falling back to the city
        marker for a region that ended up without a drawn cell."""
        return self._centroids.get(region.name, self._points[region.name])

    @staticmethod
    def _tag(region_name: str) -> str:
        return "region:" + region_name

    # -- interaction ------------------------------------------------------

    def _bind_events(self) -> None:
        for region in MAP_REGIONS:
            tag = self._tag(region.name)
            self.tag_bind(tag, "<Button-1>", self._make_click_handler(region))
            self.tag_bind(tag, "<Double-Button-1>", self._make_activate_handler(region))
            self.tag_bind(tag, "<Enter>", self._make_hover_handler(region.name))
            self.tag_bind(tag, "<Leave>", self._make_hover_handler(None))

        # Safety net: a click that lands on the outer border (or in a sliver
        # between two territories) still resolves to the nearest region.
        self.bind("<Button-1>", self._on_background_click)

    def _make_click_handler(self, region: Region) -> Callable[[tk.Event], str]:
        def handler(_event: tk.Event) -> str:
            self._on_select(region)
            return "break"

        return handler

    def _make_activate_handler(self, region: Region) -> Callable[[tk.Event], str]:
        def handler(_event: tk.Event) -> str:
            self._on_select(region)
            if self._on_activate is not None:
                self._on_activate(region)
            return "break"

        return handler

    def _make_hover_handler(self, name: Optional[str]) -> Callable[[tk.Event], None]:
        def handler(_event: tk.Event) -> None:
            self._hovered = name
            self.configure(cursor="hand2" if name else "")
            self._refresh_styles()
            self._on_hover(REGIONS_BY_NAME[name] if name else None)

        return handler

    def _on_background_click(self, event: tk.Event) -> None:
        """Fires only when no territory handled the click itself, because
        the item handlers return "break"."""
        nearest = self._nearest_city(event.x, event.y)
        if nearest is None:
            return

        # Ignore clicks far outside the country instead of snapping to a
        # region the user never aimed at.
        x, y = self._points[nearest.name]
        if math.hypot(x - event.x, y - event.y) <= self.BACKGROUND_CLICK_LIMIT:
            self._on_select(nearest)

    def _nearest_city(self, x: float, y: float) -> Optional[Region]:
        best: Optional[Region] = None
        best_distance = float("inf")
        for region in MAP_REGIONS:
            px, py = self._points[region.name]
            distance = math.hypot(px - x, py - y)
            if distance < best_distance:
                best, best_distance = region, distance
        return best

    # -- state ------------------------------------------------------------

    def set_selected(self, region_name: Optional[str]) -> None:
        self._selected = region_name
        self._refresh_styles()

    def _refresh_styles(self) -> None:
        for region in MAP_REGIONS:
            is_selected = region.name == self._selected
            is_hovered = region.name == self._hovered

            cell = self._cells.get(region.name)
            if cell is not None:
                if is_selected:
                    fill, line, line_width = Palette.LAND_SELECTED, Palette.BRAND_DARK, 2.2
                elif is_hovered:
                    fill, line, line_width = Palette.LAND_HOVER, Palette.REGION_LINE, 1.4
                else:
                    fill, line, line_width = Palette.LAND, Palette.REGION_LINE, 1.4
                self.itemconfig(cell, fill=fill, outline=line, width=line_width)
                if is_selected or is_hovered:
                    self.tag_raise(cell)
                    self.tag_raise("outline")

            self.itemconfig(
                self._labels[region.name],
                fill=Palette.BRAND_DARK if is_selected else Palette.TEXT,
                font=(Font.FAMILY, 8, "bold") if not is_selected else (Font.FAMILY, 9, "bold"),
            )

        # Keep the country border and every region name above the
        # territories, whichever cell was just raised for highlighting.
        self.tag_raise("outline")
        for region in MAP_REGIONS:
            self.tag_raise(self._labels[region.name])


# ============================================================================
# Dialogs
# ============================================================================

class ModalDialog(tk.Toplevel):
    """Base class handling modality, centring, Escape and the result value."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        size: Optional[Tuple[int, int]] = None,
        bg: str = Palette.BG,
    ) -> None:
        super().__init__(parent)
        self.parent = parent
        self.result = None

        self.title(title)
        self.configure(bg=bg)
        self.resizable(False, False)
        self.transient(parent)
        if size is not None:
            self.geometry("{0}x{1}".format(*size))

        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _e: self.cancel())

    def show(self):
        self.update_idletasks()
        self._center_on_parent()
        self.grab_set()
        self.focus_force()
        self.wait_window(self)
        return self.result

    def cancel(self) -> None:
        self.result = None
        self.destroy()

    def _center_on_parent(self) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        x = self.parent.winfo_rootx() + (self.parent.winfo_width() - width) // 2
        y = self.parent.winfo_rooty() + (self.parent.winfo_height() - height) // 3
        self.geometry("+{0}+{1}".format(max(x, 0), max(y, 0)))


class NetworkInfoDialog(ModalDialog):
    """Scrollable reference sheet for one network type."""

    def __init__(self, parent: tk.Misc, network: NetworkType) -> None:
        super().__init__(parent, f"{network.name} - Reference", (600, 560), bg=Palette.CARD)

        header = tk.Frame(self, bg=Palette.CARD)
        header.pack(fill="x", padx=28, pady=(24, 4))

        tk.Canvas(
            header, width=14, height=14, bg=network.color, highlightthickness=0
        ).pack(side="left", pady=6)

        tk.Label(
            header,
            text=network.name,
            font=Font.TITLE,
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(side="left", padx=10)

        build_logo(header, Palette.CARD, height=26).pack(side="right", pady=6)

        body = tk.Frame(self, bg=Palette.SURFACE)
        body.pack(fill="both", expand=True, padx=28)

        scrollbar = tk.Scrollbar(body)
        scrollbar.pack(side="right", fill="y")

        text = tk.Text(
            body,
            wrap="word",
            font=(Font.FAMILY, 10),
            bg=Palette.SURFACE,
            fg=Palette.TEXT,
            relief="flat",
            padx=16,
            pady=14,
            yscrollcommand=scrollbar.set,
        )
        text.insert("1.0", network.info.strip())
        text.config(state="disabled")
        text.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=text.yview)

        RoundedButton(
            self,
            text="Close",
            command=self.cancel,
            width=120,
            height=38,
            radius=8,
            button_color=Palette.PRIMARY,
            hover_color=Palette.PRIMARY_DARK,
            surrounding_color=Palette.CARD,
        ).pack(pady=18)


class ChoiceDialog(ModalDialog):
    """A titled dialog that asks the user to pick one card from a list."""

    def __init__(
        self,
        parent: tk.Misc,
        window_title: str,
        heading: str,
        question: str,
        size: Tuple[int, int],
    ) -> None:
        super().__init__(parent, window_title, size, bg=Palette.CARD)

        build_logo(self, Palette.CARD, height=32).pack(pady=(18, 4))

        tk.Label(
            self,
            text=heading,
            font=(Font.FAMILY, 18, "bold"),
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(4, 4))

        tk.Label(
            self,
            text=question,
            font=Font.BODY,
            bg=Palette.CARD,
            fg=Palette.MUTED,
            wraplength=430,
            justify="center",
        ).pack(pady=(0, 16))

    def add_card(
        self,
        title: str,
        subtitle: str,
        on_click: Callable[[], None],
        selected: bool = False,
        info_command: Optional[Callable[[], None]] = None,
    ) -> SelectableCard:
        card = SelectableCard(
            self, title, subtitle, on_click, on_activate=on_click, info_command=info_command
        )
        card.pack(fill="x", padx=44, pady=4)
        card.set_selected(selected)
        return card

    def add_cancel(self) -> None:
        flat_button(self, "Cancel", self.cancel, font=Font.SMALL).pack(pady=(18, 16))


class ConfirmDialog(ModalDialog):
    """Ask the user to confirm an action that throws work away.

    ``show()`` returns True only when the user actively confirms; closing
    the window, pressing Escape or choosing Cancel all return None.
    """

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        heading: str,
        message: str,
        details: Sequence[str] = (),
        confirm_text: str = "Confirm",
    ) -> None:
        height = 300 + 18 * len(details)
        super().__init__(parent, title, (470, height), bg=Palette.CARD)

        build_logo(self, Palette.CARD, height=32).pack(pady=(18, 6))

        tk.Label(
            self,
            text=heading,
            font=(Font.FAMILY, 17, "bold"),
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(2, 6))

        tk.Label(
            self,
            text=message,
            font=Font.BODY,
            bg=Palette.CARD,
            fg=Palette.MUTED,
            wraplength=380,
            justify="center",
        ).pack(pady=(0, 12))

        if details:
            listing = tk.Frame(self, bg=Palette.SURFACE, padx=18, pady=12)
            listing.pack(fill="x", padx=44)
            for line in details:
                tk.Label(
                    listing,
                    text=f"•  {line}",
                    font=Font.SMALL_BOLD,
                    bg=Palette.SURFACE,
                    fg=Palette.TEXT,
                    anchor="w",
                ).pack(fill="x")

        footer = tk.Frame(self, bg=Palette.CARD)
        footer.pack(pady=(20, 18))

        flat_button(footer, "Cancel", self.cancel, font=Font.BODY_BOLD).grid(
            row=0, column=0, padx=6
        )

        RoundedButton(
            footer,
            text=confirm_text,
            command=self._confirm,
            width=190,
            height=42,
            radius=9,
            button_color=Palette.DANGER,
            hover_color="#B91C1C",
            surrounding_color=Palette.CARD,
        ).grid(row=0, column=1, padx=6)

    def _confirm(self) -> None:
        self.result = True
        self.destroy()


class DuctDialog(ChoiceDialog):
    """Pick the planned duct configuration."""

    def __init__(self, parent: tk.Misc, current: Optional[DuctOption], cable_count: int) -> None:
        super().__init__(
            parent,
            "Implementation Plan",
            "Implementation Plan",
            "In how many directions are the new ducts planned?",
            (560, 470),
        )

        for option in DUCT_OPTIONS:
            note = option.description
            if cable_count and cable_count < option.min_cables:
                note += f"  (min. {option.min_cables} cables)"
            self.add_card(
                option.name,
                note,
                on_click=lambda o=option: self._choose(o),
                selected=current is not None and current.name == option.name,
                info_command=lambda o=option: self._open_example(o),
            )

        self.add_cancel()

    def _open_example(self, option: DuctOption) -> None:
        """Open the real Wyre implementation plan for this configuration."""
        path = find_asset(*option.example_files)

        if path is None or not open_in_default_viewer(path):
            messagebox.showwarning(
                "Example Plan Not Available",
                f"The example plan for '{option.name}' could not be opened.\n\n"
                f"Expected one of:\n  " + "\n  ".join(option.example_files) + "\n\n"
                "Searched in:\n  " + "\n  ".join(asset_roots()),
                parent=self,
            )

    def _choose(self, option: DuctOption) -> None:
        self.result = option
        self.destroy()


class HfcLoopDialog(ChoiceDialog):
    """Ask whether several HFC/Access cables share one loop.

    Replaces the plain yes/no/cancel message box, so the question reads the
    same way as every other choice in the app.
    """

    def __init__(self, parent: tk.Misc, cable_count: int) -> None:
        super().__init__(
            parent,
            "HFC Loop Configuration",
            "HFC Loop Configuration",
            f"{cable_count} HFC/Access cables are selected. "
            "Are they running in the same loop?",
            (500, 390),
        )

        self.add_card(
            "Same loop",
            "All HFC/Access cables belong to one loop.",
            on_click=lambda: self._choose(0.0),
        )
        self.add_card(
            "Different loops",
            "The cables belong to separate loops around the POT/HE.",
            on_click=lambda: self._choose(HFC_DIFFERENT_LOOP_PENALTY),
        )

        self.add_cancel()

    def _choose(self, score: float) -> None:
        self.result = score
        self.destroy()


class RegionDialog(ModalDialog):
    """Select a region: a Flemish city from the map, or Wallonia aside."""

    def __init__(self, parent: tk.Misc, current: Optional[Region]) -> None:
        super().__init__(parent, "Select Region", (790, 670), bg=Palette.CARD)
        self._pending: Optional[Region] = current

        tk.Label(
            self,
            text="Select Your Region",
            font=(Font.FAMILY, 20, "bold"),
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(22, 2))

        tk.Label(
            self,
            text="Click a location on the map. Double-click to confirm directly.",
            font=Font.BODY,
            bg=Palette.CARD,
            fg=Palette.MUTED,
        ).pack(pady=(0, 14))

        self.map = FlandersMap(
            self,
            on_select=self._on_select,
            on_hover=self._on_hover,
            on_activate=lambda _r: self._confirm(),
            width=700,
            height=310,
        )
        self.map.pack(padx=40)
        self.map.set_selected(current.name if current else None)

        self._build_off_map_options()

        self.status = tk.Label(
            self,
            text="No region selected",
            font=Font.BODY_BOLD,
            bg=Palette.CARD,
            fg=Palette.MUTED,
        )
        self.status.pack(pady=(10, 4))

        footer = tk.Frame(self, bg=Palette.CARD)
        footer.pack(pady=(4, 20))

        flat_button(footer, "Cancel", self.cancel).grid(row=0, column=0, padx=6)
        self.confirm_button = RoundedButton(
            footer,
            text="Confirm Region",
            command=self._confirm,
            width=190,
            height=42,
            radius=9,
            button_color=Palette.SUCCESS,
            hover_color=Palette.SUCCESS_DARK,
            surrounding_color=Palette.CARD,
        )
        self.confirm_button.grid(row=0, column=1, padx=6)

        self._update_status(current)

    def _build_off_map_options(self) -> None:
        """Regions that are not on the Flanders map get their own cards."""
        header = tk.Frame(self, bg=Palette.CARD)
        header.pack(fill="x", padx=40, pady=(16, 6))

        tk.Frame(header, bg=Palette.BORDER, height=1).pack(
            side="left", fill="x", expand=True, pady=8
        )
        tk.Label(
            header,
            text="OUTSIDE FLANDERS",
            font=Font.TINY,
            bg=Palette.CARD,
            fg=Palette.FAINT,
        ).pack(side="left", padx=12)
        tk.Frame(header, bg=Palette.BORDER, height=1).pack(
            side="left", fill="x", expand=True, pady=8
        )

        self.off_map_cards: Dict[str, SelectableCard] = {}
        for region in OFF_MAP_REGIONS:
            card = SelectableCard(
                self,
                title=region.name,
                subtitle=region.note,
                on_click=lambda r=region: self._on_select(r),
                on_activate=self._confirm,
            )
            card.pack(fill="x", padx=40, pady=3)
            card.set_selected(self._pending is not None and self._pending.name == region.name)
            self.off_map_cards[region.name] = card

    def _on_select(self, region: Region) -> None:
        self._pending = region
        self.map.set_selected(region.name if region.on_map else None)
        for name, card in self.off_map_cards.items():
            card.set_selected(name == region.name)
        self._update_status(region)

    def _on_hover(self, region: Optional[Region]) -> None:
        if region is None:
            self._update_status(self._pending)
        else:
            self.status.config(text=region.name, fg=Palette.PRIMARY)

    def _update_status(self, region: Optional[Region]) -> None:
        if region is None:
            self.status.config(text="No region selected", fg=Palette.MUTED)
        else:
            self.status.config(text=f"Selected: {region.name}", fg=Palette.BRAND_DARK)

    def _confirm(self) -> None:
        if self._pending is None:
            messagebox.showinfo(
                "No Region Selected",
                "Click a location on the map first.",
                parent=self,
            )
            return
        self.result = self._pending
        self.destroy()


class ResultDialog(ModalDialog):
    """Show the final rating together with its score breakdown."""

    BAR_WIDTH = 440

    def __init__(self, parent: tk.Misc, rating: Rating) -> None:
        super().__init__(parent, "Project Rating", (560, 570), bg=Palette.CARD)
        self.rating = rating

        build_logo(self, Palette.CARD, height=32).pack(pady=(18, 2))

        tk.Label(
            self,
            text="Project Rating Result",
            font=Font.TITLE,
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(2, 14))

        self._build_score_block(rating)
        self._build_bar(rating)
        self._build_breakdown(rating)
        self._build_footer()

    @staticmethod
    def _readonly_entry(
        parent: tk.Misc, text: str, font: Tuple, fg: str, bg: str
    ) -> tk.Entry:
        """A label the user can select and copy with Ctrl+C.

        Tk labels do not support text selection, so the value is shown in a
        read-only Entry styled to look like a label.
        """
        entry = tk.Entry(
            parent,
            font=font,
            fg=fg,
            readonlybackground=bg,
            bg=bg,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            justify="center",
            width=max(len(text) + 1, 6),
            cursor="xterm",
        )
        entry.insert(0, text)
        entry.configure(state="readonly")
        return entry

    def _build_score_block(self, rating: Rating) -> None:
        block = tk.Frame(self, bg=Palette.SURFACE, padx=20, pady=16)
        block.pack(fill="x", padx=34)

        self.score_entry = self._readonly_entry(
            block, f"{rating.value:.1f}", Font.DISPLAY, rating.color, Palette.SURFACE
        )
        self.score_entry.pack()

        tk.Label(
            block,
            text="out of 10",
            font=Font.SMALL,
            bg=Palette.SURFACE,
            fg=Palette.FAINT,
        ).pack()

        self.category_entry = self._readonly_entry(
            block, rating.category, Font.HEADING, Palette.TEXT, Palette.SURFACE
        )
        self.category_entry.pack(pady=(6, 0))

        tk.Label(
            block,
            text="Select the score or category to copy it, or use the button below.",
            font=Font.TINY,
            bg=Palette.SURFACE,
            fg=Palette.FAINT,
        ).pack(pady=(8, 0))

    def _build_bar(self, rating: Rating) -> None:
        bar = tk.Canvas(
            self,
            width=self.BAR_WIDTH,
            height=26,
            bg=Palette.CARD,
            highlightthickness=0,
        )
        bar.pack(pady=(18, 6))

        bar.create_polygon(
            rounded_rect_points(0, 6, self.BAR_WIDTH, 20, 7),
            fill=Palette.BORDER,
            outline="",
        )

        filled = max(self.BAR_WIDTH * rating.value / 10.0, 14.0)
        bar.create_polygon(
            rounded_rect_points(0, 6, filled, 20, 7),
            fill=rating.color,
            outline="",
        )

        for step in range(1, 10):
            x = self.BAR_WIDTH * step / 10.0
            bar.create_line(x, 20, x, 24, fill=Palette.FAINT)

    @staticmethod
    def _network_summary(rating: Rating) -> str:
        return "   ".join(
            f"{network.name} ×{rating.counts[network.name]}"
            for network in NETWORK_TYPES
            if rating.counts.get(network.name)
        )

    def _build_breakdown(self, rating: Rating) -> None:
        rows: List[Tuple[str, str]] = [
            ("Region", rating.region.name),
            ("Duct configuration", rating.duct.name),
            ("Networks", self._network_summary(rating)),
        ]
        if rating.loop_score:
            rows.append(("HFC loops", "Different loops"))

        table = tk.Frame(self, bg=Palette.CARD)
        table.pack(fill="x", padx=40, pady=(14, 10))
        table.grid_columnconfigure(1, weight=1)

        for index, (label, value) in enumerate(rows):
            tk.Label(
                table,
                text=label,
                font=Font.SMALL,
                bg=Palette.CARD,
                fg=Palette.MUTED,
                anchor="w",
            ).grid(row=index, column=0, sticky="w", pady=3, padx=(0, 14))

            tk.Label(
                table,
                text=value,
                font=Font.SMALL_BOLD,
                bg=Palette.CARD,
                fg=Palette.TEXT,
                anchor="w",
                wraplength=330,
                justify="left",
            ).grid(row=index, column=1, sticky="w", pady=3)

    def _build_footer(self) -> None:
        footer = tk.Frame(self, bg=Palette.CARD)
        footer.pack(pady=(10, 18))

        self.copy_button = flat_button(
            footer,
            "Copy result",
            self._copy_result,
            font=Font.BODY_BOLD,
        )
        self.copy_button.grid(row=0, column=0, padx=6)

        RoundedButton(
            footer,
            text="Close",
            command=self.cancel,
            width=140,
            height=40,
            radius=9,
            button_color=Palette.PRIMARY,
            hover_color=Palette.PRIMARY_DARK,
            surrounding_color=Palette.CARD,
        ).grid(row=0, column=1, padx=6)

    def _copy_result(self) -> None:
        """Put a one-line summary of the rating on the clipboard."""
        rating = self.rating
        summary = (
            f"{rating.value:.1f}/10 - {rating.category}  "
            f"[{rating.region.name} | {rating.duct.name} | "
            f"{self._network_summary(rating)}]"
        )

        self.clipboard_clear()
        self.clipboard_append(summary)
        self.update()  # keep the clipboard alive after this window closes

        self.copy_button.config(text="Copied ✓", fg=Palette.BRAND_DARK)
        self.after(1500, self._reset_copy_button)

    def _reset_copy_button(self) -> None:
        if self.copy_button.winfo_exists():
            self.copy_button.config(text="Copy result", fg=Palette.TEXT)


# ============================================================================
# Main window components
# ============================================================================

class StepBar(tk.Frame):
    """Numbered workflow indicator that ticks off completed steps."""

    STEPS = ("Choose region", "Duct plan", "Add cables", "Calculate")

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bg=Palette.SURFACE_ALT, padx=16, pady=10)
        self._chips: List[Tuple[tk.Label, tk.Label]] = []

        for index, title in enumerate(self.STEPS):
            if index:
                tk.Label(
                    self,
                    text="→",
                    font=Font.BODY,
                    bg=Palette.SURFACE_ALT,
                    fg=Palette.FAINT,
                ).pack(side="left", padx=10)

            number = tk.Label(
                self,
                text=str(index + 1),
                font=Font.SMALL_BOLD,
                bg=Palette.BORDER,
                fg=Palette.MUTED,
                width=3,
                pady=2,
            )
            number.pack(side="left")

            text = tk.Label(
                self,
                text=title,
                font=Font.SMALL_BOLD,
                bg=Palette.SURFACE_ALT,
                fg=Palette.MUTED,
            )
            text.pack(side="left", padx=(6, 0))

            self._chips.append((number, text))

    def set_done(self, index: int, done: bool) -> None:
        number, text = self._chips[index]
        if done:
            number.config(bg=Palette.SUCCESS, fg="white", text="✓")
            text.config(fg=Palette.SUCCESS_DARK)
        else:
            number.config(bg=Palette.BORDER, fg=Palette.MUTED, text=str(index + 1))
            text.config(fg=Palette.MUTED)


class SelectorRow(tk.Frame):
    """A labelled read-out with a Change button (used for region and duct)."""

    def __init__(
        self,
        parent: tk.Misc,
        caption: str,
        accent: str,
        command: Callable[[], None],
        shortcut: str,
        on_clear: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=Palette.SURFACE, padx=14, pady=10)

        tk.Label(
            self, text="●", font=Font.SMALL, bg=Palette.SURFACE, fg=accent
        ).pack(side="left")

        tk.Label(
            self,
            text=caption,
            font=Font.SMALL,
            bg=Palette.SURFACE,
            fg=Palette.MUTED,
        ).pack(side="left", padx=(6, 8))

        self.value_label = tk.Label(
            self,
            text="Not selected",
            font=Font.BODY_BOLD,
            bg=Palette.SURFACE,
            fg=Palette.FAINT,
        )
        self.value_label.pack(side="left")

        # Packed first, so it keeps the right-hand edge of the row.
        flat_button(
            self,
            f"Change  ({shortcut})",
            command,
            font=Font.TINY,
            padx=10,
            pady=4,
        ).pack(side="right")

        # Only shown once there is something to clear.
        self.clear_button = flat_button(
            self,
            "Clear",
            on_clear,
            bg=Palette.SURFACE,
            fg=Palette.FAINT,
            active_bg=Palette.SURFACE,
            font=Font.TINY,
            padx=6,
            pady=4,
        )

    def set_value(self, value: Optional[str]) -> None:
        if value:
            self.value_label.config(text=value, fg=Palette.TEXT)
            if not self.clear_button.winfo_ismapped():
                self.clear_button.pack(side="right", padx=(0, 4))
        else:
            self.value_label.config(text="Not selected", fg=Palette.FAINT)
            self.clear_button.pack_forget()


class NetworkCard(tk.Frame):
    """One network type: add / remove cables and open its reference sheet."""

    def __init__(
        self,
        parent: tk.Misc,
        network: NetworkType,
        on_add: Callable[[str], None],
        on_remove: Callable[[str], None],
        on_info: Callable[[NetworkType], None],
    ) -> None:
        super().__init__(parent, bg=Palette.SURFACE, padx=10, pady=8)
        self.network = network

        header = tk.Frame(self, bg=Palette.SURFACE)
        header.pack(fill="x")

        self.count_label = tk.Label(
            header,
            text="",
            font=Font.SMALL_BOLD,
            bg=Palette.SURFACE,
            fg=Palette.SUCCESS_DARK,
            width=4,
            anchor="w",
        )
        self.count_label.pack(side="left")

        tk.Button(
            header,
            text="ⓘ",
            font=Font.BODY_BOLD,
            bg=Palette.SURFACE,
            fg=Palette.PRIMARY,
            activebackground=Palette.SURFACE,
            activeforeground=Palette.PRIMARY_DARK,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            width=2,
            cursor="hand2",
            command=lambda: on_info(network),
        ).pack(side="right")

        RoundedButton(
            self,
            text=network.name,
            command=lambda: on_add(network.name),
            width=158,
            height=48,
            radius=10,
            button_color=network.color,
            hover_color=Palette.BORDER,
            text_color="#111827",
            surrounding_color=Palette.SURFACE,
            font=Font.SMALL_BOLD,
        ).pack(pady=(2, 4))

        self.remove_button = flat_button(
            header,
            "−",
            lambda: on_remove(network.name),
            bg=Palette.SURFACE,
            fg=Palette.FAINT,
            font=Font.BODY_BOLD,
            padx=6,
            pady=0,
        )
        self.remove_button.pack(side="left")

    def set_count(self, count: int) -> None:
        """Show the tally and reveal the remove button only when there is
        something to remove."""
        self.count_label.config(text=f"×{count}" if count else "")
        if count:
            self.remove_button.config(state="normal", fg=Palette.DANGER)
            if not self.remove_button.winfo_ismapped():
                self.remove_button.pack(side="left")
        else:
            self.remove_button.pack_forget()


# ============================================================================
# Application
# ============================================================================

class RatingApp(tk.Tk):
    """Main window and application state."""

    WIDTH = 940
    HEIGHT = 880

    def __init__(self) -> None:
        super().__init__()

        self.selected_networks: List[str] = []
        self.region: Optional[Region] = None
        self.duct: Optional[DuctOption] = None

        self.title(f"{COMPANY} - {APP_TITLE}")
        self.configure(bg=Palette.BG)
        self.minsize(880, 700)
        self._apply_geometry()
        self._apply_icon()

        self._build_ui()
        self._bind_shortcuts()
        self._refresh()

    # -- window setup -----------------------------------------------------

    def _apply_geometry(self) -> None:
        """Fit the window to the screen, so nothing is clipped on laptops."""
        width = min(self.WIDTH, self.winfo_screenwidth() - 80)
        height = min(self.HEIGHT, self.winfo_screenheight() - 100)
        x = (self.winfo_screenwidth() - width) // 2
        y = max((self.winfo_screenheight() - height) // 2 - 20, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _apply_icon(self) -> None:
        """Use the company logo as the window/taskbar icon when available."""
        icon = load_logo(self, height=32)
        if icon is not None:
            self._icon = icon  # Tk does not keep its own reference
            try:
                self.iconphoto(True, icon)
            except tk.TclError:
                pass

    def _build_ui(self) -> None:
        card = tk.Frame(self, bg=Palette.CARD)
        card.pack(fill="both", expand=True, padx=24, pady=22)

        self._build_header(card)
        self._build_steps(card)
        self._build_selectors(card)
        self._build_summary(card)
        # Packed before the grid so the bottom-anchored footer always keeps
        # its space, however tall the rest of the card grows.
        self._build_footer(card)
        self._build_network_grid(card)
        self._build_actions(card)

    def _build_header(self, parent: tk.Misc) -> None:
        brand_bar = tk.Frame(parent, bg=Palette.CARD)
        brand_bar.pack(fill="x", padx=30, pady=(18, 0))

        build_logo(brand_bar, Palette.CARD, height=54).pack(side="left")

        tk.Frame(parent, bg=Palette.BORDER, height=1).pack(fill="x", padx=30, pady=(6, 0))

        tk.Label(
            parent,
            text=APP_TITLE,
            font=Font.TITLE,
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(16, 2))

        tk.Label(
            parent,
            text=APP_SUBTITLE,
            font=Font.BODY,
            bg=Palette.CARD,
            fg=Palette.MUTED,
        ).pack(pady=(0, 16))

    def _build_steps(self, parent: tk.Misc) -> None:
        self.step_bar = StepBar(parent)
        self.step_bar.pack(padx=36, pady=(0, 16))

    def _build_selectors(self, parent: tk.Misc) -> None:
        row = tk.Frame(parent, bg=Palette.CARD)
        row.pack(fill="x", padx=36)
        row.grid_columnconfigure(0, weight=1, uniform="selector")
        row.grid_columnconfigure(1, weight=1, uniform="selector")

        self.region_row = SelectorRow(
            row, "Region", Palette.PRIMARY, self.choose_region, "Ctrl+R",
            on_clear=self.clear_region,
        )
        self.region_row.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.duct_row = SelectorRow(
            row, "Duct plan", Palette.ACCENT, self.choose_duct, "Ctrl+D",
            on_clear=self.clear_duct,
        )
        self.duct_row.grid(row=0, column=1, sticky="ew", padx=(6, 0))

    def _build_summary(self, parent: tk.Misc) -> None:
        frame = tk.Frame(parent, bg=Palette.SURFACE, padx=14, pady=10)
        frame.pack(fill="x", padx=36, pady=(10, 0))

        self.summary_text = tk.StringVar(value="No network selected")
        tk.Label(
            frame,
            textvariable=self.summary_text,
            font=Font.BODY,
            bg=Palette.SURFACE,
            fg=Palette.TEXT,
            anchor="w",
            justify="left",
            wraplength=640,
        ).pack(side="left")

        self.total_text = tk.StringVar(value="0 cables")
        tk.Label(
            frame,
            textvariable=self.total_text,
            font=Font.SMALL_BOLD,
            bg=Palette.SURFACE,
            fg=Palette.MUTED,
        ).pack(side="right")

    def _build_network_grid(self, parent: tk.Misc) -> None:
        tk.Label(
            parent,
            text="Choose Network Types",
            font=Font.SUBHEADING,
            bg=Palette.CARD,
            fg=Palette.TEXT,
        ).pack(pady=(20, 2))

        tk.Label(
            parent,
            text="Click a type to add a cable. Click it again to add another.",
            font=Font.SMALL,
            bg=Palette.CARD,
            fg=Palette.MUTED,
        ).pack(pady=(0, 10))

        grid = tk.Frame(parent, bg=Palette.CARD)
        grid.pack()

        columns = 4
        for column in range(columns):
            grid.grid_columnconfigure(column, uniform="network")

        self.network_cards: Dict[str, NetworkCard] = {}
        for index, network in enumerate(NETWORK_TYPES):
            card = NetworkCard(
                grid,
                network,
                on_add=self.add_network,
                on_remove=self.remove_network,
                on_info=self.show_network_info,
            )
            card.grid(
                row=index // columns,
                column=index % columns,
                padx=9,
                pady=9,
                sticky="nsew",
            )
            self.network_cards[network.name] = card

    def _build_actions(self, parent: tk.Misc) -> None:
        actions = tk.Frame(parent, bg=Palette.CARD)
        actions.pack(pady=(14, 6))

        flat_button(
            actions, "↶  Undo last  (Ctrl+Z)", self.undo_last
        ).grid(row=0, column=0, padx=5)

        self.clear_cables_button = flat_button(
            actions,
            "Clear cables",
            self.clear_selection,
            bg=Palette.DANGER_SOFT,
            fg="#B91C1C",
            active_bg="#FCA5A5",
            font=Font.BODY_BOLD,
        )
        self.clear_cables_button.grid(row=0, column=1, padx=5)

        self.reset_button = flat_button(
            actions,
            "Reset everything",
            self.reset_all,
            bg=Palette.DANGER_SOFT,
            fg="#B91C1C",
            active_bg="#FCA5A5",
            font=Font.BODY_BOLD,
        )
        self.reset_button.grid(row=0, column=2, padx=5)

        self.calculate_button = RoundedButton(
            parent,
            text="Calculate Rating",
            command=self.calculate,
            width=320,
            height=58,
            radius=14,
            button_color=Palette.SUCCESS,
            hover_color=Palette.SUCCESS_DARK,
            surrounding_color=Palette.CARD,
            font=(Font.FAMILY, 12, "bold"),
        )
        self.calculate_button.pack(pady=(8, 4))

    def _build_footer(self, parent: tk.Misc) -> None:
        tk.Label(
            parent,
            text=f"Project Complexity Assessment Tool  ·  {COMPANY} {COMPANY_LOCATION}",
            font=Font.SMALL,
            bg=Palette.CARD,
            fg=Palette.FAINT,
        ).pack(side="bottom", pady=14)

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-r>", lambda _e: self.choose_region())
        self.bind("<Control-d>", lambda _e: self.choose_duct())
        self.bind("<Control-z>", lambda _e: self.undo_last())
        self.bind("<Return>", lambda _e: self.calculate())

    # -- state changes ----------------------------------------------------

    def add_network(self, name: str) -> None:
        self.selected_networks.append(name)
        self._refresh()

    def remove_network(self, name: str) -> None:
        if name in self.selected_networks:
            self.selected_networks.remove(name)
            self._refresh()

    def undo_last(self) -> None:
        if self.selected_networks:
            self.selected_networks.pop()
            self._refresh()

    def clear_selection(self) -> None:
        if self.selected_networks:
            self.selected_networks.clear()
            self._refresh()

    def clear_region(self) -> None:
        self.region = None
        self._refresh()

    def clear_duct(self) -> None:
        self.duct = None
        self._refresh()

    def reset_all(self) -> None:
        """Return the calculator to its starting state, after confirming.

        Everything here is unrecoverable, so a misclick must not be enough
        to trigger it.
        """
        if not self._has_any_input():
            return

        details: List[str] = []
        if self.region is not None:
            details.append(f"Region: {self.region.name}")
        if self.duct is not None:
            details.append(f"Duct plan: {self.duct.name}")
        if self.selected_networks:
            total = len(self.selected_networks)
            details.append(f"{total} cable{'' if total == 1 else 's'} selected")

        confirmed = ConfirmDialog(
            self,
            title="Reset Everything",
            heading="Reset everything?",
            message=(
                "This clears the whole form and cannot be undone. "
                "The following will be removed:"
            ),
            details=details,
            confirm_text="Yes, reset everything",
        ).show()

        if not confirmed:
            return

        self.selected_networks.clear()
        self.region = None
        self.duct = None
        self._refresh()

    def _has_any_input(self) -> bool:
        return bool(self.selected_networks) or self.region is not None or self.duct is not None

    def choose_region(self) -> None:
        region = RegionDialog(self, self.region).show()
        if region is not None:
            self.region = region
            self._refresh()

    def choose_duct(self) -> None:
        duct = DuctDialog(self, self.duct, len(self.selected_networks)).show()
        if duct is not None:
            self.duct = duct
            self._refresh()

    def show_network_info(self, network: NetworkType) -> None:
        NetworkInfoDialog(self, network).show()

    def _refresh(self) -> None:
        """Push the current state into every widget that displays it."""
        counts = Counter(self.selected_networks)

        for name, card in self.network_cards.items():
            card.set_count(counts.get(name, 0))

        if self.selected_networks:
            parts = [
                f"{network.name} ×{counts[network.name]}"
                for network in NETWORK_TYPES
                if counts.get(network.name)
            ]
            self.summary_text.set("    ".join(parts))
        else:
            self.summary_text.set("No network selected")

        total = len(self.selected_networks)
        self.total_text.set("1 cable" if total == 1 else f"{total} cables")

        self.region_row.set_value(self.region.name if self.region else None)
        self.duct_row.set_value(self.duct.name if self.duct else None)

        # Grey out the destructive buttons when there is nothing to lose.
        self.clear_cables_button.config(
            state="normal" if self.selected_networks else "disabled",
            fg="#B91C1C" if self.selected_networks else Palette.FAINT,
        )
        self.reset_button.config(
            state="normal" if self._has_any_input() else "disabled",
            fg="#B91C1C" if self._has_any_input() else Palette.FAINT,
        )

        self.step_bar.set_done(0, self.region is not None)
        self.step_bar.set_done(1, self.duct is not None)
        self.step_bar.set_done(2, bool(self.selected_networks))
        self.step_bar.set_done(
            3,
            self.region is not None and self.duct is not None and bool(self.selected_networks),
        )

    # -- calculation ------------------------------------------------------

    def _validate(self) -> bool:
        if self.region is None:
            messagebox.showwarning(
                "Region Not Selected",
                "Select a region on the map before calculating the rating.",
                parent=self,
            )
            return False

        if not self.selected_networks:
            messagebox.showwarning(
                "No Network Selected",
                "Select at least one network type.",
                parent=self,
            )
            return False

        if self.duct is None:
            messagebox.showwarning(
                "Duct Configuration Not Selected",
                "Select a duct configuration before calculating the rating.",
                parent=self,
            )
            return False

        cables = len(self.selected_networks)
        if cables < self.duct.min_cables:
            messagebox.showwarning(
                "Invalid Configuration",
                f"'{self.duct.name}' requires at least {self.duct.min_cables} cables, "
                f"but {cables} {'is' if cables == 1 else 'are'} selected.\n\n"
                "Add more cables or choose a different duct configuration.",
                parent=self,
            )
            return False

        return True

    def _ask_hfc_loop_score(self) -> Optional[float]:
        """Ask about HFC loops when several HFC cables are involved.

        Returns the score, or ``None`` when the user cancels.
        """
        hfc_cables = Counter(self.selected_networks).get("HFC/Access", 0)
        if hfc_cables <= 1:
            return 0.0

        return HfcLoopDialog(self, hfc_cables).show()

    def calculate(self) -> None:
        if not self._validate():
            return

        loop_score = self._ask_hfc_loop_score()
        if loop_score is None:
            return

        assert self.region is not None and self.duct is not None
        rating = build_rating(self.selected_networks, self.region, self.duct, loop_score)
        ResultDialog(self, rating).show()


def main() -> None:
    RatingApp().mainloop()


if __name__ == "__main__":
    main()
