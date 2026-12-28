"""Produce a public underside label and a separate private Wi-Fi insert."""
import argparse
import hashlib
import json
from pathlib import Path

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas


def qr(pdf, value, x, y, size):
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=4)
    code.add_data(value, optimize=0)
    matrix = code.get_matrix()
    unit = size * mm / len(matrix)
    path = pdf.beginPath()
    for i, row in enumerate(reversed(matrix)):
        for j, black in enumerate(row):
            if black:
                path.rect(x * mm + j * unit, y * mm + i * unit, unit, unit)
    pdf.setFillColorRGB(0, 0, 0)
    pdf.drawPath(path, fill=1, stroke=0)


def document(file, width, height, title):
    pdf = Canvas(file, pagesize=A4)
    pdf.setTitle(title)
    pdf.translate(25 * mm, 220 * mm)
    pdf.setLineWidth(0.35)
    pdf.setStrokeColorRGB(.32, .26, .23)
    for x, dx in ((0, -1), (width, 1)):
        for y, dy in ((0, -1), (height, 1)):
            pdf.line((x + dx) * mm, y * mm, (x + 4 * dx) * mm, y * mm)
            pdf.line(x * mm, (y + dy) * mm, x * mm, (y + 4 * dy) * mm)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(0, -11 * mm, f"{title}   /   {width} x {height} mm   /   A4 at 100%")
    pdf.setFillColorRGB(.22, .12, .09)
    pdf.roundRect(0, 0, width * mm, height * mm, 2 * mm, stroke=0, fill=1)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.roundRect(1.5 * mm, 1.5 * mm, (height - 3) * mm, (height - 3) * mm,
                  mm, stroke=0, fill=1)
    return pdf


def line(pdf, x, y, text, size, font="Helvetica"):
    pdf.setFont(font, size)
    pdf.drawString(x * mm, y * mm, text)


def render(root, card=False):
    if any((p / ".git").exists() for p in (root, *root.parents)):
        raise ValueError("Use a private provisioning directory outside Git")
    fingerprint = hashlib.sha256((root / "device.der").read_bytes()).hexdigest().upper()
    ssid = "BrewGuard-" + fingerprint[:6]
    config = json.loads((root / "wifi-ap.json").read_text(encoding="ascii"))
    if config.get("mode") != "ap" or config.get("ssid") != ssid:
        raise ValueError("Direct Wi-Fi configuration does not match device.der")
    if not card:
        with (root / "BrewGuard-label.pdf").open("xb") as file:
            pdf = document(file, 64, 30, "BrewGuard   /   Underside")
            line(pdf, 32, 21, "BrewGuard", 14, "Helvetica-Bold")
            line(pdf, 32, 15, ssid, 8, "Courier-Bold")
            pdf.setFillColorRGB(1, .77, .62)
            line(pdf, 32, 8, "SCAN IN APP", 9, "Helvetica-Bold")
            line(pdf, 32, 4, "Local Wi-Fi   /   v1", 7)
            qr(pdf, "BREWGUARD:1:" + fingerprint, 1.5, 1.5, 27)
            pdf.save()
        return
    password = config["password"]
    if not 12 <= len(password) <= 63 or any(not 33 <= ord(c) <= 126 for c in password):
        raise ValueError("Invalid hotspot credentials")
    escaped = "".join(("\\" if c in '\\;,:"' else "") + c for c in password)
    with (root / "BrewGuard-WiFi-private.pdf").open("xb") as file:
        pdf = document(file, 105, 50, "BrewGuard   /   Private setup card")
        line(pdf, 52, 42, "BrewGuard", 14, "Helvetica-Bold")
        line(pdf, 52, 36, "01   Join Wi-Fi with phone camera", 8, "Helvetica-Bold")
        line(pdf, 52, 31, ssid, 9, "Courier-Bold")
        for i in range(0, len(password), 32):
            line(pdf, 52, 26 - (i // 32) * 4, password[i:i + 32], 7, "Courier")
        line(pdf, 52, 16, "02   Scan underside in the app", 8, "Helvetica-Bold")
        line(pdf, 52, 11, "Admin tag > Admin tools > Pair phone", 7.5)
        pdf.setFillColorRGB(1, .77, .62)
        line(pdf, 52, 5, "PRIVATE   /   Keep this card safe", 8, "Helvetica-Bold")
        qr(pdf, f"WIFI:T:WPA;S:{ssid};P:{escaped};;", 1.5, 1.5, 47)
        pdf.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--private-card", action="store_true", help="Print password on a separate insert")
    args = parser.parse_args()
    render(args.directory.resolve(), args.private_card)
