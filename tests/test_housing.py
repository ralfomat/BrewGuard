"""Verify the shipped P1S plate against its STL files and the KiCad v0.1 drills."""

import math
import re
import struct
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "hardware" / "enclosure" / "p1s"
SMD = CASE / "SMD-430753034832"
PCB = ROOT / "hardware" / "pcb"
PARTS = {"Unterteil": "base", "Steckdeckel": "lid", "Tasterkappe": "key",
         "RFID-Halteclip": "retainer", "Tasterachse WS-TASV": "plunger",
         "J3-Einsatz": "guide"}


def fabrication(archive, offset_x, offset_y):
    """Convert Gerber mm and Excellon inches to assembled case coordinates."""
    with zipfile.ZipFile(PCB / archive) as files:
        def read(suffix):
            name, = (n for n in files.namelist() if n.endswith(suffix))
            return files.read(name).decode("ascii")

        edge = read("Edge_Cuts.gbr")
        xy = re.findall(r"X(\d+)Y-(\d+)D0[12]", edge)
        left, top = (min(map(int, axis)) / 1e6 for axis in zip(*xy))

        def holes(suffix, diameter):
            drill = read(suffix)
            tool, = re.findall(r"(T\d+)C" + re.escape(diameter), drill)
            data = drill.split("G05")[1].split(tool)[1].split("T")[0]
            return [(offset_x + float(x) * 25.4 - left, offset_y - float(y) * 25.4 + top)
                    for x, y in re.findall(r"X([\d.]+)Y-([\d.]+)", data)]

        mounts = holes("-NPTH.drl", "0.0866")
        pins = holes("-PTH.drl", "0.0320" if archive.startswith("keypad/") else "0.0551")
        return mounts, pins


class HousingTests(unittest.TestCase):
    def load_plate(self, path):
        with zipfile.ZipFile(path) as plate:
            model = ElementTree.fromstring(plate.read("3D/3dmodel.model"))
        self.items = model.findall(".//{*}item")
        self.names, self.points, self.faces = {}, {}, {}
        for obj in model.findall(".//{*}object"):
            part = PARTS[obj.get("name")]
            self.names[obj.get("id")] = part
            self.points[part] = [tuple(float(v.get(k)) for k in "xyz")
                                 for v in obj.findall(".//{*}vertex")]
            self.faces[part] = [tuple(int(t.get(k)) for k in ("v1", "v2", "v3"))
                                for t in obj.findall(".//{*}triangle")]

    def check_meshes(self):
        for part, faces in self.faces.items():
            with self.subTest(part=part):
                edges = Counter(edge for a, b, c in faces for edge in ((a, b), (b, c), (c, a)))
                self.assertTrue(all(a != b and n == edges[b, a] == 1
                                    for (a, b), n in edges.items()))
                folder = SMD if part == "plunger" else CASE
                data = (folder / (part + ".stl")).read_bytes()
                self.assertEqual(struct.unpack_from("<I", data, 80)[0], len(faces))
                self.assertEqual(len(data), 84 + 50 * len(faces))
                # The plate exporters preserve STL triangle order.
                for face, record in zip(faces, struct.iter_unpack("<12fH", data[84:])):
                    coords = (value for i in face for value in self.points[part][i])
                    self.assertLess(max(abs(a - b) for a, b in zip(coords, record[3:12])), 1e-5)

    def check_placement(self, expected):
        self.assertEqual(Counter(self.names[p.get("objectid")] for p in self.items), expected)
        boxes = []
        for item in self.items:
            points = self.points[self.names[item.get("objectid")]]
            transform = list(map(float, item.get("transform").split()))
            self.assertEqual(transform[:9], [1, 0, 0, 0, 1, 0, 0, 0, 1])
            box = [(min(axis) + d, max(axis) + d)
                   for axis, d in zip(zip(*points), transform[9:])]
            self.assertEqual(box[2][0], 0)
            self.assertTrue(all(0 <= low < high <= 256 for low, high in box))
            self.assertTrue(box[0][0] > 18 or box[1][0] > 28)
            for other in boxes:
                self.assertTrue(any(a > d or b < c for (a, b), (c, d) in zip(box, other)))
            boxes.append(box)

    def test_closed_meshes_and_matching_stls(self):
        self.load_plate(CASE / "BrewGuard-P1S.3mf")
        self.check_meshes()

    def test_print_placement(self):
        self.load_plate(CASE / "BrewGuard-P1S.3mf")
        self.check_placement({"base": 1, "lid": 1, "key": 3, "retainer": 2, "guide": 1})

    def test_smd_plates(self):
        for name, expected in [
            ("Tasterachsen-3x.3mf", {"plunger": 3}),
            ("BrewGuard-P1S-SMD.3mf",
             {"base": 1, "lid": 1, "plunger": 3, "retainer": 2, "guide": 1}),
        ]:
            with self.subTest(plate=name):
                self.load_plate(SMD / name)
                self.check_placement(expected)
                self.check_meshes()

    def test_tl6100d_cap_travel(self):
        self.load_plate(CASE / "BrewGuard-P1S.3mf")
        key = [(math.hypot(x - 4.3, y - 4.3), z) for x, y, z in self.points["key"]]
        flange = max(z for r, z in key if r > 4.29)
        pocket = min(z for r, z in key if r < 2)
        self.assertAlmostEqual(min(r for r, z in key if z < pocket), 2.1, delta=0.01)
        self.assertAlmostEqual(max(r for r, z in key if z > flange), 3.16, places=4)
        # 10 mm TL6100D with a 3 mm actuator and 0.5 mm stroke.
        free = 9.2 - flange + pocket - 10
        self.assertAlmostEqual(free, 0.4, places=4)
        self.assertGreater(max(z for r, z in key) - flange - 2.8 - free - 0.5, 0)
        self.assertGreater(9.2 - flange - free - 0.5, 3.65)

    def test_wurth_plunger_travel(self):
        self.load_plate(SMD / "BrewGuard-P1S-SMD.3mf")
        points = self.points["plunger"]
        shoulder = max(z for x, y, z in points if math.hypot(x, y) > 4.29)
        height = max(z for _, _, z in points)
        stem = max(math.hypot(x, y) for x, y, z in points if z > shoulder)
        self.assertAlmostEqual(stem, 3.16, places=4)
        self.assertAlmostEqual(shoulder, 5.4)
        # Use the actual lid surface, keyboard boss and bore on the printed lid.
        lid = self.points["lid"]
        bore = [(math.hypot(x - 80.29, y - 39.294), z) for x, y, z in lid
                if abs(math.hypot(x - 80.29, y - 39.294) - 3.42) < 0.001]
        self.assertGreaterEqual(len(bore), 24)
        self.assertAlmostEqual(min(r for r, _ in bore) - stem, 0.26, places=3)
        skin = max(z for _, z in bore)
        board = max(z for x, y, z in lid if math.hypot(x - 91.46, y - 42.508) < 2)
        # WS-TASV datasheet limits before solder and print tolerances.
        for switch_height in (3.1, 3.4, 3.7):
            free = board - skin - switch_height - shoulder
            self.assertGreater(free, 0)
            self.assertGreater(height - shoulder - skin - free - 0.7, 0)

    def test_drills_and_switches_in_assembly(self):
        self.load_plate(CASE / "BrewGuard-P1S.3mf")
        # The lid prints face down and rotates about Y for assembly.
        lid = [(108 - x, y, z) for x, y, z in self.points["lid"]]

        def ring(points, center, height, radius):
            vertices = [(x, y) for x, y, z in points if abs(z - height) < 0.001
                        and abs(math.dist((x, y), center) - radius) < 0.003]
            self.assertGreaterEqual(len(vertices), 12, center)
            for axis in zip(*vertices):
                self.assertAlmostEqual(max(axis) - min(axis), 2 * radius, delta=0.04)

        main, j3 = fabrication("mainboard/Coffee-Guard gerber.zip", 33.7148, 83.8)
        keyboard, pins = fabrication("keypad/keyboard-B_Cu.zip", 14, 45)
        self.assertEqual((len(main), len(keyboard), len(pins)), (4, 4, 12))
        for center in main:
            ring(self.points["base"], center, 7.6, 0.825)
        # Center the actual 5 mm terminal on the middle 5.08 mm PCB pad.
        self.assertEqual(len(j3), 3)
        guide = [(x + 80.4, y + 72.6, z) for x, y, z in self.points["guide"]]
        self.assertAlmostEqual(max(z for x, y, z in guide), 19.8, places=4)
        rear = {tuple(round(v, 2) for v in p) for p in self.points["base"]}
        for (px, py), x in zip(sorted(j3), (75.4, 80.4, 85.4)):
            self.assertAlmostEqual(px, x, delta=0.09)
            self.assertAlmostEqual(py, 78.2882, delta=0.01)
            for z in (0, 1.8):
                ring(guide, (x, 78.2882), z, 1.7)
            for y in (84.4, 88):
                for dx in (-2, 2):
                    for z in (10.55, 16.45):
                        self.assertIn((x + dx, y, z), rear)
        # Blind M2 pilot holes behind the recessed USB-C flange.
        ports = [(x, z, y) for x, y, z in self.points["base"]]
        for x in (13.6, 29.6):
            for y in (81.1, 86.4):
                ring(ports, (x, 15), y, 0.825)
        # The integral apron slides inside the rear opening of the J3 guide.
        apron = [(x, y, 42.8 - z) for x, y, z in lid if z > 18]
        self.assertAlmostEqual(min(z for x, y, z in apron) - 21.8, 0.35, places=4)
        self.assertTrue(all(71.8 < x < 89 and y >= 86 for x, y, z in apron))
        for center in keyboard:
            ring(lid, center, 12, 0.825)
        # Each switch has four pins on a 7.62 x 5.08 mm rectangle.
        while pins:
            corner = min(pins)
            group = [p for p in pins if math.dist(corner, p) < 9.2]
            self.assertEqual(len(group), 4)
            center = tuple(sum(axis) / 4 for axis in zip(*group))
            for height in (0, 2.8):
                ring(lid, center, height, 3.42)
            pins = [p for p in pins if p not in group]
