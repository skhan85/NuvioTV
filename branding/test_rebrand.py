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
    def test_rename_scrubs_all_visible_nuvio_and_preserves_urls_and_aiocard(self):
        self.assertEqual(rebrand.rename("Welcome to Nuvio"), "Welcome to KhanFliX")
        self.assertEqual(rebrand.rename("Sign in to your Nuvio account"), "Sign in to your KhanFliX account")
        self.assertEqual(rebrand.rename("Get NuvioTV %@", "release_update_install_title"), "Get KhanFliX %@")
        self.assertEqual(rebrand.rename("NuvioTV isn't tracked", "atvloadly_status_not_tracked"), "KhanFliX isn't tracked")
        self.assertEqual(rebrand.rename("NUVIO", "library_source_nuvio"), "KHANFLIX")
        self.assertEqual(rebrand.rename("api.nuvio.tv is the official server"), "api.nuvio.tv is the official server")
        self.assertEqual(
            rebrand.rename('Add the "Nuvio plugins" card so Nuvio stays synced.'),
            'Add the "Nuvio plugins" card so KhanFliX stays synced.',
        )

    def test_multiline_l10n_status_and_interpolated_strings_are_rebranded_in_swift(self):
        sample = """
struct Demo {
    @AppStorage(SettingsKey.profileName) private var profileName = "Nuvio User"
    var sortLabel: String {
        switch self {
        case .nuvioSync: return "Nuvio Sync"
        case .nuvioLibrary: return "Nuvio Library"
        }
    }
    var msg = L10n.string(
        "tvos_settings_topshelf_group_subtitle",
        fallback: "What the Apple TV home screen shows when Nuvio is in the top row of the Dock"
    )
    var auth = L10n.string(
        "auth_sign_in_nuvio",
        fallback: "Sign in to Nuvio"
    )
    var debrid = L10n.string(
        "debrid_device_auth_instructions",
        fallback: "Scan the QR and enter this code to approve Nuvio."
    )
    var license = LicenseEntry(
        id: "aetherengine",
        title: "AetherEngine",
        body: "Primary playback engine. Complete source and Nuvio's pinned changes in the NuvioTV source distribution."
    )
    func f() {
        notice = "Not started automatically: tvOS closed Nuvio soon after AIOStreams started"
        phase = .unavailable("error — restart Nuvio to try again")
        updateStatus = "1.0 is installed — restart Nuvio to use it"
        Text("Nuvio \\(session.appVersion) (\\(session.build))")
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
        self.assertIn('profileName = "KhanFliX User"', out)
        self.assertIn('case .nuvioSync: return "KhanFliX Sync"', out)
        self.assertIn('case .nuvioLibrary: return "KhanFliX Library"', out)
        self.assertIn("shows when KhanFliX is in the top row", out)
        self.assertIn("Sign in to KhanFliX", out)
        self.assertIn("approve KhanFliX.", out)
        self.assertIn("KhanFliX's pinned changes in the KhanFliX source distribution.", out)
        self.assertIn("tvOS closed KhanFliX soon", out)
        self.assertIn("restart KhanFliX to try again", out)
        self.assertIn("restart KhanFliX to use it", out)
        self.assertIn('Text("KhanFliX \\(session.appVersion) (\\(session.build))")', out)
        self.assertIn('Logger.info("Nuvio debug log stays")', out)

    def test_required_assets_present_with_expected_dimensions(self):
        assets = Path(__file__).resolve().parent / "assets"
        expected = {
            "icon-1024.png": (1024, 1024),
            "tv-wordmark.png": (278, 66),
            "tv-wordmark@2x.png": (556, 132),
            "tv-wordmark-wide.png": (1085, 344),
            "tv-launch-banner.png": (1920, 1080),
            "tv-player-icon.png": (128, 128),
            "tv-icon-original-256.png": (256, 256),
            "tv-icon-back.png": (400, 240),
            "tv-topshelf.png": (1920, 720),
            "tv-splash-2048.png": (2048, 2048),
        }
        for name, dims in expected.items():
            p = assets / name
            self.assertTrue(p.is_file(), f"missing asset {name}")
            self.assertEqual(png_size(p), dims, name)

    def test_tvos_theme_accent_splash_login_profiles_and_about_differentiation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / "tvosApp/NuvioTV"
            accent = app / "Images.xcassets/AccentColor.colorset/Contents.json"
            accent.parent.mkdir(parents=True)
            accent.write_text('{"colors":[{"idiom":"universal"}]}', encoding="utf-8")

            splash_sb = app / "SplashScreen.storyboard"
            splash_sb.parent.mkdir(parents=True, exist_ok=True)
            splash_sb.write_text(
                '<color alpha="1.000" blue="0.0784313725490196" green="0.0784313725490196" red="0.0784313725490196" customColorSpace="sRGB" colorSpace="custom"/>',
                encoding="utf-8",
            )

            settings = app / "Sources/UI/Settings/SettingsView.swift"
            settings.parent.mkdir(parents=True)
            settings.write_text(
                'enum SettingsAccent { case khanflixGold }\n'
                '@AppStorage(SettingsKey.theme) private var forkTheme = SettingsAccent.white.rawValue\n'
                '@AppStorage(SettingsKey.bodyColor) private var forkBodyColor = SettingsBackground.charcoal.rawValue\n'
                '            SettingsGroup(title: L10n.string("tvos_settings_nuviotv", fallback: "NuvioTV"), subtitle: L10n.string("tvos_settings_build_and_runtime_information", fallback: "Build and runtime information")) {\n'
                '                Text("This software uses SwiftUI, AetherEngine, MPVKit (libmpv), and Stremio-compatible catalog APIs.")\n'
                '            }\n',
                encoding="utf-8",
            )

            app_swift = app / "Sources/NuvioTVApp.swift"
            app_swift.write_text(
                'static let tvBackground = Color(red: 0.015, green: 0.015, blue: 0.018)\n'
                'static let tvAccent = Color(red: 0.94, green: 0.13, blue: 0.13)\n'
                '@AppStorage(SettingsKey.bodyColor) private var bodyColor = SettingsBackground.charcoal.rawValue\n',
                encoding="utf-8",
            )

            profile_swift = app / "Sources/UI/Profile/UserProfileView.swift"
            profile_swift.parent.mkdir(parents=True)
            profile_swift.write_text(
                '@State private var focusedColor = Color(hex: "#5E4DB2")\n'
                'private static let background = Color(hex: "#0D0D0F")\n'
                'private static let backgroundElevated = Color(hex: "#1A1A1E")\n',
                encoding="utf-8",
            )

            login_swift = app / "Sources/UI/Auth/LoginView.swift"
            login_swift.parent.mkdir(parents=True)
            login_swift.write_text(
                '        ZStack {\n'
                '            Color.tvBackground.ignoresSafeArea()\n'
                '        }\n'
                '            Image("BrandWordmark")\n',
                encoding="utf-8",
            )

            rebrand.changed.clear()
            rebrand.rebrand_tvos_theme(root)
            rebrand.rebrand_tvos_theme(root)

            domain = app / "Sources/DomainModels.swift"
            domain.write_text('let value = trimmed.isEmpty ? "Nuvio User" : trimmed\nname: "Nuvio Guest"\n', encoding="utf-8")
            rebrand.rebrand_tvos_swift_copy(root)
            rebrand.rebrand_tvos_swift_copy(root)
            self.assertIn('"KhanFliX User"', domain.read_text(encoding="utf-8"))
            self.assertIn('"KhanFliX Guest"', domain.read_text(encoding="utf-8"))

            self.assertIn("0.839", accent.read_text(encoding="utf-8"))
            self.assertIn("0.1058823529411765", splash_sb.read_text(encoding="utf-8"))
            settings_out = settings.read_text(encoding="utf-8")
            self.assertEqual(settings_out.count("APPLE TV EDITION"), 1)
            self.assertIn("SettingsAccent.khanflixGold.rawValue", settings_out)
            self.assertIn("SettingsBackground.khanflix.rawValue", settings_out)
            self.assertIn("KhanFliX for Apple TV", settings_out)
            self.assertNotIn("NuvioTV core", settings_out)
            self.assertIn("0.839", app_swift.read_text(encoding="utf-8"))
            self.assertIn("SettingsBackground.khanflix.rawValue", app_swift.read_text(encoding="utf-8"))
            self.assertIn("#0B0B1B", profile_swift.read_text(encoding="utf-8"))
            login_out = login_swift.read_text(encoding="utf-8")
            self.assertEqual(login_out.count("PRIVATE CINEMA"), 1)
            self.assertEqual(login_out.count("RadialGradient("), 1)


    def test_tvos_nuvio_launch_animation_is_replaced_with_a_stub_the_splash_cannot_play(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            anim = root / rebrand.TV_LAUNCH_ANIMATION
            anim.parent.mkdir(parents=True)
            anim.write_text('{"v":"5.7.4","fr":60,"ip":0,"op":72,"w":1080,"h":1080,'
                            '"layers":[{"nm":"N"},{"nm":"U"},{"nm":"V"},{"nm":"I"},{"nm":"O"},{"nm":"Aqua"}]}',
                            encoding="utf-8")
            rebrand.changed.clear()
            rebrand.rebrand_tvos_launch_animation(root)
            rebrand.rebrand_tvos_launch_animation(root)
            data = json.loads(anim.read_text(encoding="utf-8"))
            # No layers: the splash's wordmark animation needs the N-U-V-I-O layers, and Lottie
            # needs version, frame and layer keys, so both fall back to the still KhanFliX art.
            self.assertNotIn("layers", data)
            self.assertNotIn("v", data)
            self.assertEqual(rebrand.changed[str(anim)], 1)
            # A tree without the file (older upstream) is left alone.
            rebrand.rebrand_tvos_launch_animation(Path(d) / "missing")

if __name__ == "__main__":
    unittest.main()
