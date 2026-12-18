#!/usr/bin/env python3
"""Fork: differentiates the app completely as KhanFliX at build time.

Run by the release workflow on the patched source tree, after the patches are applied:

    python3 ../fork/branding/rebrand.py ios|tvos <source root>

Doing this at build time instead of in a patch means no upstream file carries a rename, so the
rename never clashes with upstream changes, and new upstream text is renamed automatically.

What changes: the app name, artwork, splash/launch colors, accent/theme defaults, About/Licenses
copy, and all user-facing "Nuvio" / "NuvioTV" / "Nuvio Enhanced" references across string
resources, translation catalogs, Swift/Kotlin UI literals, and device/integration labels.
What stays: bundle IDs (for in-place sideload updates), internal storage keys, notification
names, log tags, and backend API URLs (api.nuvio.tv, nuvio.tv) so account/sync stay compatible.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

NEW = "KhanFliX"

# Case-sensitive whole-word match on "Nuvio" and "NuvioTV", leaving lowercase URLs/domains
# (nuvio.tv, api.nuvio.tv, nuvioapp.space) and compound identifiers (NuvioMobile, NuvioTVOS) intact.
WORD = re.compile(r"\bNuvio\b(?![-\w])")
TV_WORD = re.compile(r"\bNuvioTV\b(?![-\w])")
AIO_PLUGINS_CARD = '"Nuvio plugins"'
AIO_PLUGINS_SENTINEL = "\x00AIO_NUVIO_PLUGINS\x00"

changed = {}


def rename(text: str, key: str = "") -> str:
    if key == "theme_white":
        return NEW
    if key == "library_source_nuvio":
        return "KHANFLIX"
    if key == "app_name":
        return NEW
    # Preserve the literal card name inside AIOStreams' own external web configuration UI.
    has_aio_card = AIO_PLUGINS_CARD in text
    if has_aio_card:
        text = text.replace(AIO_PLUGINS_CARD, AIO_PLUGINS_SENTINEL)
    text = text.replace("Nuvio Enhanced", NEW)
    text = text.replace("Nuvio Mobile", NEW)
    text = text.replace("Nuvio TV", NEW)
    text = WORD.sub(NEW, text)
    text = TV_WORD.sub(NEW, text)
    if has_aio_card:
        text = text.replace(AIO_PLUGINS_SENTINEL, AIO_PLUGINS_CARD)
    return text


def note(path: Path, count: int):
    if count:
        changed[str(path)] = changed.get(str(path), 0) + count


def must_replace(path: Path, old: str, new: str):
    s = path.read_text(encoding="utf-8")
    if old not in s:
        if new in s:
            return
        sys.exit(f"::error::rebrand: '{old}' not found in {path}; upstream moved the app name.")
    path.write_text(s.replace(old, new), encoding="utf-8")
    note(path, 1)


def replace_if_present(path: Path, old: str, new: str) -> bool:
    if not path.is_file():
        return False
    s = path.read_text(encoding="utf-8")
    if old not in s or new in s:
        return False
    path.write_text(s.replace(old, new, 1), encoding="utf-8")
    note(path, 1)
    return True


def replace_all_if_present(path: Path, replacements: list[tuple[str, str]]) -> bool:
    if not path.is_file():
        return False
    s = path.read_text(encoding="utf-8")
    s2 = s
    for old, new in replacements:
        if old in s2:
            s2 = s2.replace(old, new)
    if s2 == s:
        return False
    path.write_text(s2, encoding="utf-8")
    note(path, 1)
    return True


def rebrand_strings_xml(path: Path):
    s = path.read_text(encoding="utf-8")
    count = 0

    def repl(m):
        nonlocal count
        key, body = m.group(2), m.group(3)
        new_body = rename(body, key)
        if new_body != body:
            count += 1
        return m.group(1) + new_body + m.group(4)

    s2 = re.sub(r'(<(?:string|item)\b[^>]*?name="([^"]+)"[^>]*>)(.*?)(</(?:string|item)>)', repl, s, flags=re.S)
    if s2 != s:
        path.write_text(s2, encoding="utf-8")
    note(path, count)


def rebrand_plist_usage(path: Path):
    s = path.read_text(encoding="utf-8")
    count = 0

    def repl(m):
        nonlocal count
        new = rename(m.group(2))
        count += new != m.group(2)
        return m.group(1) + new + m.group(3)

    s2 = re.sub(r"(<key>NS\w+UsageDescription</key>\s*<string>)(.*?)(</string>)", repl, s, flags=re.S)
    if s2 != s:
        path.write_text(s2, encoding="utf-8")
    note(path, count)


def rebrand_catalog_json(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    count = 0
    for _, table in data.items():
        if not isinstance(table, dict):
            continue
        for key, value in table.items():
            if isinstance(value, str):
                new = rename(value, key)
                if new != value:
                    table[key] = new
                    count += 1
    if count:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note(path, count)


# Visible Swift string literals (Text, alerts, labels, buttons, L10n fallbacks, descriptions, etc.).
SWIFT_VISIBLE = re.compile(
    r'((?:\bText\(\s*|\.alert\(\s*|\bLabel\(\s*|\bButton\(\s*|\.navigationTitle\(\s*|\.accessibilityLabel\(\s*|'
    r'\btitle:\s*|\bsubtitle:\s*|\bmessage:\s*|\bdetail:\s*|\bfooter:\s*|\bbody:\s*|\bdescription:\s*|'
    r'\bfallback:\s*|\bnotice\s*=\s*|\bupdateStatus\s*=\s*|\bsummary\s*=\s*|\.unavailable\(\s*|'
    r'\bprofileName\s*=\s*|settingsProfileName\s*=\s*|case\s+\.?(?:nuvioSync|nuvioLibrary|local)\s*:\s*return\s+|'
    r'ServerDiscoveryError\.\w+\(\s*|Self\.note\(\s*)")((?:[^"\\\n]|\\.)*)(")'
)
SWIFT_MULTILINE_L10N = re.compile(
    r'(L10n\.(?:string|format)\(\s*"([^"]+)"\s*,\s*(?:[^)]*?\n\s*)?fallback:\s*")((?:[^"\\]|\\.)*)(")',
    re.S,
)


def rebrand_swift(path: Path):
    s = path.read_text(encoding="utf-8")
    if "Nuvio" not in s:
        return
    count = 0

    def ml_repl(m):
        nonlocal count
        key, body = m.group(2), m.group(3)
        new = rename(body, key)
        if new != body:
            count += 1
        return m.group(1) + new + m.group(4)

    s = SWIFT_MULTILINE_L10N.sub(ml_repl, s)
    out = []
    for line in s.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith("//") or stripped.startswith("print(") or "Logger" in line or ".log(" in line:
            out.append(line)
            continue

        def repl(m):
            nonlocal count
            prefix = line[: m.start()]
            key = re.search(r'L10n\.(?:string|format)\(\s*"([^"]+)"', prefix)
            new = rename(m.group(2), key.group(1) if key else "")
            count += new != m.group(2)
            return m.group(1) + new + m.group(3)

        out.append(SWIFT_VISIBLE.sub(repl, line))
    if count:
        path.write_text("\n".join(out), encoding="utf-8")
    note(path, count)


def install_art(root: Path, mapping: dict, optional: set | None = None):
    """Copies the KhanFliX artwork from branding/assets over the upstream files."""
    optional = optional or set()
    for asset, targets in mapping.items():
        source = ASSETS / asset
        if not source.is_file():
            if asset in optional:
                continue
            sys.exit(f"::error::rebrand: missing artwork branding/assets/{asset}")
        for target in targets:
            path = root / target
            if not path.is_file():
                if asset in optional or target in optional:
                    continue
                sys.exit(f"::error::rebrand: {target} not found; upstream moved its artwork.")
            if path.read_bytes() != source.read_bytes():
                shutil.copyfile(source, path)
                note(path, 1)


def rebrand_tvos_theme(root: Path):
    """Applies KhanFliX's Champagne Gold AccentColor, Midnight Indigo surfaces, defaults, and About lockup."""
    app = root / "tvosApp/NuvioTV"

    accent_json = app / "Images.xcassets/AccentColor.colorset/Contents.json"
    if accent_json.is_file():
        desired_accent = json.dumps(
            {
                "colors": [
                    {
                        "color": {
                            "color-space": "srgb",
                            "components": {
                                "alpha": "1.000",
                                "blue": "0.502",
                                "green": "0.729",
                                "red": "0.839",
                            },
                        },
                        "idiom": "universal",
                    }
                ],
                "info": {"author": "xcode", "version": 1},
            },
            indent=2,
        ) + "\n"
        if accent_json.read_text(encoding="utf-8") != desired_accent:
            accent_json.write_text(desired_accent, encoding="utf-8")
            note(accent_json, 1)

    replace_all_if_present(
        app / "Images.xcassets/SplashScreenBackground.colorset/Contents.json",
        [
            ('"red": "0.0784313725490196"', '"red": "0.0431372549019608"'),
            ('"green": "0.0784313725490196"', '"green": "0.0431372549019608"'),
            ('"blue": "0.0784313725490196"', '"blue": "0.1058823529411765"'),
        ],
    )
    replace_if_present(
        app / "SplashScreen.storyboard",
        '<color alpha="1.000" blue="0.0784313725490196" green="0.0784313725490196" red="0.0784313725490196" customColorSpace="sRGB" colorSpace="custom"/>',
        '<color alpha="1.000" blue="0.1058823529411765" green="0.0431372549019608" red="0.0431372549019608" customColorSpace="sRGB" colorSpace="custom"/>',
    )

    settings_swift = app / "Sources/UI/Settings/SettingsView.swift"
    has_khanflix_enum = settings_swift.is_file() and "case khanflixGold" in settings_swift.read_text(encoding="utf-8")
    if settings_swift.is_file():
        s = settings_swift.read_text(encoding="utf-8")
        s_orig = s
        about_anchors = (
            f'            SettingsGroup(title: L10n.string("tvos_settings_nuviotv", fallback: "{NEW}"), subtitle: L10n.string("tvos_settings_build_and_runtime_information", fallback: "Build and runtime information")) {{',
            '            SettingsGroup(title: L10n.string("tvos_settings_nuviotv", fallback: "NuvioTV"), subtitle: L10n.string("tvos_settings_build_and_runtime_information", fallback: "Build and runtime information")) {',
        )
        about_anchor = next((a for a in about_anchors if a in s), None)
        if "APPLE TV EDITION" not in s and about_anchor is not None:
            lockup = (
                '            HStack(spacing: 18) {\n'
                '                Image("BrandWordmark")\n'
                '                    .resizable()\n'
                '                    .scaledToFit()\n'
                '                    .frame(height: 36)\n'
                '                Text("APPLE TV EDITION")\n'
                '                    .font(.system(size: 16, weight: .bold))\n'
                '                    .tracking(2.5)\n'
                '                    .foregroundColor(Color(red: 0.839, green: 0.729, blue: 0.502))\n'
                '                    .padding(.horizontal, 14)\n'
                '                    .padding(.vertical, 6)\n'
                '                    .background(\n'
                '                        Capsule(style: .continuous)\n'
                '                            .fill(Color(red: 0.471, green: 0.392, blue: 0.784).opacity(0.28))\n'
                '                    )\n'
                '                    .overlay(\n'
                '                        Capsule(style: .continuous)\n'
                '                            .stroke(Color(red: 0.839, green: 0.729, blue: 0.502).opacity(0.45), lineWidth: 1)\n'
                '                    )\n'
                '                Spacer()\n'
                '            }\n'
                '            .padding(.bottom, 6)\n\n'
            )
            s = s.replace(about_anchor, lockup + about_anchor, 1)

        old_oss = 'Text("This software uses SwiftUI, AetherEngine, MPVKit (libmpv), and Stremio-compatible catalog APIs.")'
        new_oss = 'Text("KhanFliX for Apple TV — built with SwiftUI, AetherEngine, MPVKit (libmpv), and Stremio-compatible catalog APIs.")'
        if old_oss in s:
            s = s.replace(old_oss, new_oss, 1)

        if has_khanflix_enum:
            for old_def, new_def in [
                ("SettingsAccent.white.rawValue", "SettingsAccent.khanflixGold.rawValue"),
                ("SettingsAccent.white.color", "SettingsAccent.khanflixGold.color"),
                ("SettingsBackground.charcoal.rawValue", "SettingsBackground.khanflix.rawValue"),
                ("SettingsBackground.charcoal.color", "SettingsBackground.khanflix.color"),
            ]:
                s = s.replace(old_def, new_def)

        if s != s_orig:
            settings_swift.write_text(s, encoding="utf-8")
            note(settings_swift, 1)

    app_swift = app / "Sources/NuvioTVApp.swift"
    if app_swift.is_file():
        replacements = [
            ("static let tvBackground = Color(red: 0.015, green: 0.015, blue: 0.018)", "static let tvBackground = Color(red: 11.0 / 255.0, green: 11.0 / 255.0, blue: 27.0 / 255.0)"),
            ("static let tvCard = Color(red: 0.105, green: 0.108, blue: 0.115)", "static let tvCard = Color(red: 28.0 / 255.0, green: 27.0 / 255.0, blue: 61.0 / 255.0)"),
            ("static let tvAccent = Color(red: 0.94, green: 0.13, blue: 0.13)", "static let tvAccent = Color(red: 0.839, green: 0.729, blue: 0.502)"),
        ]
        if has_khanflix_enum:
            replacements.extend([
                ("SettingsBackground.charcoal.rawValue", "SettingsBackground.khanflix.rawValue"),
                ("SettingsAccent.white.rawValue", "SettingsAccent.khanflixGold.rawValue"),
            ])
        replace_all_if_present(app_swift, replacements)

    replace_all_if_present(
        app / "Sources/UI/Profile/UserProfileView.swift",
        [
            ('private static let background = Color(hex: "#0D0D0F")', 'private static let background = Color(hex: "#0B0B1B")'),
            ('private static let backgroundElevated = Color(hex: "#1A1A1E")', 'private static let backgroundElevated = Color(hex: "#13132B")'),
            ('@State private var focusedColor = Color(hex: "#5E4DB2")', '@State private var focusedColor = Color(hex: "#7864C8")'),
        ],
    )

    login_swift = app / "Sources/UI/Auth/LoginView.swift"
    if login_swift.is_file():
        s = login_swift.read_text(encoding="utf-8")
        old_bg = "        ZStack {\n            Color.tvBackground.ignoresSafeArea()"
        new_bg = (
            "        ZStack {\n"
            "            Color.tvBackground.ignoresSafeArea()\n"
            "            RadialGradient(\n"
            "                colors: [Color(red: 0.471, green: 0.392, blue: 0.784).opacity(0.24), .clear],\n"
            "                center: .topLeading,\n"
            "                startRadius: 40,\n"
            "                endRadius: 900\n"
            "            ).ignoresSafeArea()"
        )
        old_pane = '            Image("BrandWordmark")'
        new_pane = (
            '            Text("PRIVATE CINEMA")\n'
            '                .font(.system(size: 16, weight: .bold))\n'
            '                .tracking(3.5)\n'
            '                .foregroundColor(Color(red: 0.839, green: 0.729, blue: 0.502))\n'
            '            Image("BrandWordmark")'
        )
        s2 = s
        if "RadialGradient(" not in s2 and old_bg in s2:
            s2 = s2.replace(old_bg, new_bg, 1)
        if "PRIVATE CINEMA" not in s2 and old_pane in s2:
            s2 = s2.replace(old_pane, new_pane, 1)
        if s2 != s:
            login_swift.write_text(s2, encoding="utf-8")
            note(login_swift, 1)

    replace_if_present(
        app / "Sources/Core/Debrid/DebridDeviceAuthorization.swift",
        'URLQueryItem(name: "app", value: "Nuvio")',
        f'URLQueryItem(name: "app", value: "{NEW}")',
    )
    replace_all_if_present(
        app / "Sources/Core/Jellyfin/JellyfinClient.swift",
        [
            ('private static let deviceId = "NuvioTV-AppleTV"', f'private static let deviceId = "{NEW}-AppleTV"'),
            ('MediaBrowser Client=\\"Nuvio\\"', f'MediaBrowser Client=\\"{NEW}\\"'),
        ],
    )


def rebrand_tvos_swift_copy(root: Path):
    """Updates remaining hardcoded UI/client copy in tvOS Swift files without touching paths or keys."""
    src = root / "tvosApp/NuvioTV/Sources"
    edits = {
        "DomainModels.swift": [
            ('let value = trimmed.isEmpty ? "Nuvio User" : trimmed', f'let value = trimmed.isEmpty ? "{NEW} User" : trimmed'),
            ('name: "Nuvio Guest"', f'name: "{NEW} Guest"'),
        ],
        "NuvioTVApp.swift": [
            ('profileName: defaults.string(forKey: SettingsKey.profileName) ?? "Nuvio User"', f'profileName: defaults.string(forKey: SettingsKey.profileName) ?? "{NEW} User"'),
            ('guard let displayedProfile else { return "Nuvio Guest" }', f'guard let displayedProfile else {{ return "{NEW} Guest" }}'),
            ('return trimmed.isEmpty ? "Nuvio User" : trimmed', f'return trimmed.isEmpty ? "{NEW} User" : trimmed'),
        ],
        "Core/Sync/NuvioSyncService.swift": [
            ('self.profileSyncError = "Profile saved on this Apple TV, but Nuvio has not confirmed it yet."', f'self.profileSyncError = "Profile saved on this Apple TV, but {NEW} has not confirmed it yet."'),
            ('let remoteName = remote.name.isEmpty ? "Nuvio User" : remote.name', f'let remoteName = remote.name.isEmpty ? "{NEW} User" : remote.name'),
            ('name: "Nuvio User",', f'name: "{NEW} User",'),
            ('name: remote.name.isEmpty ? "Nuvio User" : remote.name,', f'name: remote.name.isEmpty ? "{NEW} User" : remote.name,'),
            ('"Your Nuvio session expired. Sign in again to resume syncing."', f'"Your {NEW} session expired. Sign in again to resume syncing."'),
        ],
        "Core/Plex/PlexClient.swift": [
            ('"X-Plex-Device-Name": "Nuvio (Apple TV)"', f'"X-Plex-Device-Name": "{NEW} (Apple TV)"'),
        ],
        "Core/Party/WatchPartyService+Auth.swift": [
            ('displayName: name.isEmpty ? "Nuvio" : String(name.prefix(40)),', f'displayName: name.isEmpty ? "{NEW}" : String(name.prefix(40)),'),
        ],
        "Core/Plugins/PluginAIOBridge.swift": [
            ('"A Nuvio plugin on this Apple TV"', f'"A {NEW} plugin on this Apple TV"'),
        ],
        "Core/Plugins/PluginRuntime.swift": [
            ('context.name = "Nuvio plugin"', f'context.name = "{NEW} plugin"'),
        ],
        "Core/AIO/AIOStreamsHost.swift": [
            ('— restart Nuvio to try again")', f'— restart {NEW} to try again")'),
            ('Self.note(String(format: "Nuvio saw AIOStreams', f'Self.note(String(format: "{NEW} saw AIOStreams'),
            ('parts.append("Nuvio saw it', f'parts.append("{NEW} saw it'),
            ('"Start, seconds after Nuvio opened: "', f'"Start, seconds after {NEW} opened: "'),
            ('— restart Nuvio to use it"', f'— restart {NEW} to use it"'),
            ('starts with the next start of Nuvio"', f'starts with the next start of {NEW}"'),
            ('"Ended when Nuvio was closed"', f'"Ended when {NEW} was closed"'),
            ('"Closed by tvOS while Nuvio was on screen"', f'"Closed by tvOS while {NEW} was on screen"'),
            ('"Closed by tvOS during the start, Nuvio on screen"', f'"Closed by tvOS during the start, {NEW} on screen"'),
            ('"Ended during the start without a message — tvOS probably closed Nuvio (memory?)"', f'"Ended during the start without a message — tvOS probably closed {NEW} (memory?)"'),
            ('return "Nuvio \\(appFootprintMB() ?? -1) MB, tvOS allows \\(available) MB more"', f'return "{NEW} \\(appFootprintMB() ?? -1) MB, tvOS allows \\(available) MB more"'),
            ('AIOStreamsHost.note("memory · Nuvio \\(footprint) MB (peak \\(peakMB)), tvOS allows \\(available) MB more")', f'AIOStreamsHost.note("memory · {NEW} \\(footprint) MB (peak \\(peakMB)), tvOS allows \\(available) MB more")'),
        ],
        "Core/Auth/ServerConfiguration.swift": [
            ('"This host is public and has not been verified by Nuvio."', f'"This host is public and has not been verified by {NEW}."'),
        ],
        "Models/PlayerModels.swift": [
            ('case builtIn = "Nuvio (Built-in)"', f'case builtIn = "{NEW} (Built-in)"'),
            # Settings store the raw value, so a choice saved before the rename (or synced from a
            # device without it) still means the built-in player.
            ('guard let rawValue, let player = ExternalPlayer(rawValue: rawValue) else { return .builtIn }',
             'guard let rawValue, let player = ExternalPlayer(rawValue: rawValue == "Nuvio (Built-in)" ? ExternalPlayer.builtIn.rawValue : rawValue) else { return .builtIn }'),
        ],
        "UI/Settings/SettingsView.swift": [
            ('externalPlayer == ExternalPlayer.builtIn.rawValue', 'ExternalPlayer.from(externalPlayer) == .builtIn'),
            ('"Leave blank to use Nuvio\'s built-in key, or enter a custom key — stored only on this Apple TV"', f'"Leave blank to use {NEW}\'s built-in key, or enter a custom key — stored only on this Apple TV"'),
            ('next start of Nuvio"', f'next start of {NEW}"'),
            ('and Nuvio adds the addon', f'and {NEW} adds the addon'),
            ('reopen Nuvio to start AIOStreams"', f'reopen {NEW} to start AIOStreams"'),
            ('restart Nuvio to try again"', f'restart {NEW} to try again"'),
            ('parts.append("Nuvio in total \\(app) MB")', f'parts.append("{NEW} in total \\(app) MB")'),
        ],
    }
    for rel, replacements in edits.items():
        replace_all_if_present(src / rel, replacements)


def ios(root: Path):
    install_art(root, {
        "ios-icon-1024.png": ["iosApp/iosApp/Assets.xcassets/AppIcon.appiconset/app-icon-1024.png"],
    })
    config = root / "iosApp/Configuration/Config.xcconfig"
    s = config.read_text(encoding="utf-8")
    if "INFOPLIST_KEY_CFBundleDisplayName" not in s:
        config.write_text(s.rstrip("\n") + f"\n\n// Fork: app name under the icon\nINFOPLIST_KEY_CFBundleDisplayName={NEW}\n", encoding="utf-8")
        note(config, 1)
    plist = root / "iosApp/iosApp/Info.plist"
    p = plist.read_text(encoding="utf-8")
    if "<key>CFBundleDisplayName</key>" not in p:
        p = p.replace("<dict>", f"<dict>\n\t<key>CFBundleDisplayName</key>\n\t<string>{NEW}</string>", 1)
        plist.write_text(p, encoding="utf-8")
        note(plist, 1)
    else:
        p2 = re.sub(r"(<key>CFBundleDisplayName</key>\s*<string>)[^<]*(</string>)", rf"\g<1>{NEW}\2", p, count=1)
        plist.write_text(p2, encoding="utf-8")
        note(plist, 1)
    rebrand_plist_usage(plist)
    for xml in sorted((root / "composeApp/src/commonMain/composeResources").glob("values*/strings*.xml")):
        rebrand_strings_xml(xml)
    for xml in sorted((root / "composeApp/src/androidMain/res").glob("values*/strings*.xml")):
        rebrand_strings_xml(xml)


# Upstream (bobsupra/NuvioTVOS 651b209, Dec 2026) plays Nuvio's Lottie launch animation over the
# launch splash: the Nuvio play symbol forms and the letters N-U-V-I-O are drawn in. It is vector
# data, so the artwork copied above can't cover it. The file stays (the project lists it as a
# resource), but its content is swapped for a stub that the splash can't read as an animation,
# so the splash falls back to the still launch banner (tv-launch-banner.png, KhanFliX) or, with
# Nuvio Branding off, the still wordmark (KhanFliX).
TV_LAUNCH_ANIMATION = "tvosApp/NuvioTV/Resources/LaunchAnimation/NuvioLaunchAnimation.json"
TV_LAUNCH_ANIMATION_STUB = '{"khanflix": "The Nuvio launch animation is removed at build time; the still KhanFliX splash shows instead."}\n'


def rebrand_tvos_launch_animation(root: Path):
    path = root / TV_LAUNCH_ANIMATION
    if not path.is_file():
        return
    if path.read_text(encoding="utf-8") != TV_LAUNCH_ANIMATION_STUB:
        path.write_text(TV_LAUNCH_ANIMATION_STUB, encoding="utf-8")
        note(path, 1)


def tvos(root: Path):
    app = root / "tvosApp/NuvioTV"
    brand = "tvosApp/NuvioTV/Images.xcassets/AppIcon.brandassets"
    icon = f"{brand}/App Icon.imagestack"
    store = f"{brand}/App Icon - App Store.imagestack"
    layer = "imagestacklayer/Content.imageset"
    splash = "tvosApp/NuvioTV/Images.xcassets/SplashScreenLegacy.imageset"
    install_art(root, {
        "tv-icon-back.png": [f"{icon}/Back.{layer}/content.png"],
        "tv-icon@2x-back.png": [f"{icon}/Back.{layer}/content@2x.png"],
        "tv-icon-front.png": [f"{icon}/Front.{layer}/content.png"],
        "tv-icon@2x-front.png": [f"{icon}/Front.{layer}/content@2x.png"],
        "tv-store-back.png": [f"{store}/Back.{layer}/content.png"],
        "tv-store-front.png": [f"{store}/Front.{layer}/content.png"],
        "tv-topshelf.png": [f"{brand}/Top Shelf Image.imageset/content.png"],
        "tv-topshelf@2x.png": [f"{brand}/Top Shelf Image.imageset/content@2x.png"],
        "tv-topshelfwide.png": [f"{brand}/Top Shelf Image Wide.imageset/content.png"],
        "tv-topshelfwide@2x.png": [f"{brand}/Top Shelf Image Wide.imageset/content@2x.png"],
        "tv-splash-2048.png": [f"{splash}/image.png", f"{splash}/image@2x.png", f"{splash}/image@3x.png"],
        "tv-wordmark.png": ["tvosApp/NuvioTV/Images.xcassets/BrandWordmark.imageset/wordmark.png"],
        "tv-wordmark@2x.png": ["tvosApp/NuvioTV/Images.xcassets/BrandWordmark.imageset/wordmark@2x.png"],
        "icon-1024.png": ["tvosApp/NuvioTV/Resources/AppIcon.png"],
    })
    xc = "tvosApp/NuvioTV/Images.xcassets"
    alt_art = {
        "tv-wordmark-wide.png": [f"{xc}/NuvioWordmark.imageset/NuvioWordmark.png"],
        "tv-launch-banner.png": ["tvosApp/NuvioTV/NuvioLaunchBanner.png"],
        "tv-player-icon.png": [
            f"{xc}/player_nuvio.imageset/player_nuvio.png",
            f"{xc}/player_nuvio_liquidglass.imageset/player_nuvio_liquidglass.png",
        ],
        "tv-player-icon-original.png": [f"{xc}/player_nuvio_original.imageset/player_nuvio_original.png"],
        "tv-player-icon-arctic-blue.png": [f"{xc}/player_nuvio_arcticblue.imageset/player_nuvio_arcticblue.png"],
        "tv-player-icon-copper.png": [f"{xc}/player_nuvio_copper.imageset/player_nuvio_copper.png"],
        "tv-player-icon-emerald.png": [f"{xc}/player_nuvio_emerald.imageset/player_nuvio_emerald.png"],
        "tv-player-icon-graphite.png": [f"{xc}/player_nuvio_graphite.imageset/player_nuvio_graphite.png"],
        "tv-player-icon-rose-gold.png": [f"{xc}/player_nuvio_rosegold.imageset/player_nuvio_rosegold.png"],
        "tv-icon-original-256.png": [
            f"{xc}/NuvioIconPreviewOriginal.imageset/preview.png",
            f"{xc}/NuvioIconPreviewClassic.imageset/preview.png",
            f"{xc}/NuvioIconPreviewLiquidGlass.imageset/preview.png",
        ],
        "tv-icon-arctic-blue-256.png": [f"{xc}/NuvioIconPreviewArcticBlue.imageset/preview.png"],
        "tv-icon-copper-256.png": [f"{xc}/NuvioIconPreviewCopper.imageset/preview.png"],
        "tv-icon-emerald-256.png": [f"{xc}/NuvioIconPreviewEmerald.imageset/preview.png"],
        "tv-icon-graphite-256.png": [f"{xc}/NuvioIconPreviewGraphite.imageset/preview.png"],
        "tv-icon-rose-gold-256.png": [f"{xc}/NuvioIconPreviewRoseGold.imageset/preview.png"],
        "tv-icon-back.png": [
            f"{xc}/BrandIconSeasonal.imagestack/Back.{layer}/content.png",
            *[f"{xc}/NuvioIcon{v}.imagestack/Back.{layer}/content.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
            *[f"{xc}/NuvioIcon{v}Seasonal.imagestack/Back.{layer}/content.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
        ],
        "tv-icon@2x-back.png": [
            f"{xc}/BrandIconSeasonal.imagestack/Back.{layer}/content@2x.png",
            *[f"{xc}/NuvioIcon{v}.imagestack/Back.{layer}/content@2x.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
            *[f"{xc}/NuvioIcon{v}Seasonal.imagestack/Back.{layer}/content@2x.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
        ],
        "tv-icon-front.png": [
            f"{xc}/BrandIconSeasonal.imagestack/Front.{layer}/content.png",
            *[f"{xc}/NuvioIcon{v}.imagestack/Front.{layer}/content.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
            *[f"{xc}/NuvioIcon{v}Seasonal.imagestack/Front.{layer}/content.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
        ],
        "tv-icon@2x-front.png": [
            f"{xc}/BrandIconSeasonal.imagestack/Front.{layer}/content@2x.png",
            *[f"{xc}/NuvioIcon{v}.imagestack/Front.{layer}/content@2x.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
            *[f"{xc}/NuvioIcon{v}Seasonal.imagestack/Front.{layer}/content@2x.png" for v in ("Original", "ArcticBlue", "Copper", "Emerald", "Graphite", "RoseGold", "LiquidGlass")],
        ],
    }
    install_art(root, alt_art, optional=set(alt_art.keys()) | {t for ts in alt_art.values() for t in ts})
    must_replace(app / "Info.plist", "<string>Nuvio TV</string>", f"<string>{NEW}</string>")
    must_replace(root / "tvosApp/TopShelf/Info.plist", "<string>NuvioTV Top Shelf</string>", f"<string>{NEW} Top Shelf</string>")
    rebrand_plist_usage(app / "Info.plist")
    rebrand_catalog_json(app / "Resources/AppLanguageCatalog.json")
    for swift in sorted((app / "Sources").rglob("*.swift")):
        rebrand_swift(swift)
    rebrand_tvos_theme(root)
    rebrand_tvos_swift_copy(root)
    rebrand_tvos_launch_animation(root)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("ios", "tvos"):
        sys.exit("usage: rebrand.py ios|tvos <source root>")
    root = Path(sys.argv[2]).resolve()
    (ios if sys.argv[1] == "ios" else tvos)(root)
    total = sum(changed.values())
    print(f"Renamed the app to {NEW}: {total} change(s) in {len(changed)} file(s).")
    for path, count in sorted(changed.items()):
        print(f"  {count:4d}  {Path(path).relative_to(root)}")


if __name__ == "__main__":
    main()
