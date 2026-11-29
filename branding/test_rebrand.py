#!/usr/bin/env python3
"""Unit tests and asset sanity checks for KhanFliX tvOS branding/rebrand.py."""
import struct
import tempfile
import unittest
from pathlib import Path

import rebrand


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not PNG"
    w, h = struct.unpack(">II", data[16:24])
    return w, h


class RebrandTests(unittest.TestCase):
    def test_rename_preserves_service_phrases_and_renames_app(self):
        self.assertEqual(rebrand.rename("Welcome to Nuvio"), "Welcome to KhanFliX")
        self.assertEqual(rebrand.rename("Sign in to your Nuvio account"), "Sign in to your Nuvio account")
        self.assertEqual(rebrand.rename("Get NuvioTV %@", "release_update_install_title"), "Get NuvioTV %@")
        self.assertEqual(rebrand.rename("NuvioTV isn't tracked", "atvloadly_status_not_tracked"), "KhanFliX isn't tracked")

    def test_multiline_l10n_and_status_strings_are_rebranded_in_swift(self):
        sample = """
struct Demo {
    var msg = L10n.string(
        "tvos_settings_topshelf_group_subtitle",
        fallback: "What the Apple TV home screen shows when Nuvio is in the top row of the Dock"
    )
    var kept = L10n.string(
        "auth_sign_in_nuvio",
        fallback: "Sign in to Nuvio"
    )
    var debrid = L10n.string(
        "debrid_device_auth_instructions",
        fallback: "Scan the QR and enter this code to approve Nuvio."
    )
    func f() {
        notice = "Not started automatically: tvOS closed Nuvio soon after AIOStreams started"
        phase = .unavailable("error — restart Nuvio to try again")
        updateStatus = "1.0 is installed — restart Nuvio to use it"
        Logger.info("Nuvio debug log stays")
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "Sample.swift"
            p.write_text(sample, encoding="utf-8")
            rebrand.changed.clear()
            rebrand.rebrand_swift(p)
            out = p.read_text(encoding="utf-8")
        self.assertIn("shows when KhanFliX is in the top row", out)
        self.assertIn("Sign in to Nuvio", out)
        self.assertIn("approve KhanFliX.", out)
        self.assertIn("tvOS closed KhanFliX soon", out)
        self.assertIn("restart KhanFliX to try again", out)
        self.assertIn("restart KhanFliX to use it", out)
        self.assertIn('Logger.info("Nuvio debug log stays")', out)

    def test_required_assets_present_with_expected_dimensions(self):
        assets = Path(__file__).resolve().parent / "assets"
        expected = {
            "icon-1024.png": (1024, 1024),
            "tv-wordmark.png": (278, 66),
            "tv-wordmark@2x.png": (556, 132),
            "tv-icon-back.png": (400, 240),
            "tv-topshelf.png": (1920, 720),
            "tv-splash-2048.png": (2048, 2048),
        }
        for name, dims in expected.items():
            p = assets / name
            self.assertTrue(p.is_file(), f"missing asset {name}")
            self.assertEqual(png_size(p), dims, name)


if __name__ == "__main__":
    unittest.main()
