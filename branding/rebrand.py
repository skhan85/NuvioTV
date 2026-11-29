#!/usr/bin/env python3
"""Fork: renames the app to KhanFliX at build time.

Run by the release workflow on the patched source tree, after the patches are applied:

    python3 ../fork/branding/rebrand.py ios|tvos <source root>

Doing this at build time instead of in a patch means no upstream file carries a rename, so the
rename never clashes with upstream changes, and new upstream text is renamed automatically.

What changes: the name under the icon, and the word "Nuvio" in on-screen text (string
resources, translation catalogs, tvOS fallback strings and Text/alert literals).
What stays: anything that is data or names the Nuvio service: the bundle ID, keys, URLs,
enum raw values, stored defaults ("Nuvio User", "Nuvio Guest"), HTTP headers, file paths,
log lines, licences and credits, and phrases such as "Nuvio account" or "Nuvio Sync".
"""
import json
import re
import shutil
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

NEW = "KhanFliX"

# "Nuvio" followed by one of these names the Nuvio service, a stored value or another
# Nuvio app, not this app, so it is kept.
PROTECTED_NEXT = (
    r"account|Account|accounts|Sync|sync|session|Session|server|servers|backend|web|Web|"
    r"Android|Mobile|mobile|Desktop|desktop|Supporter|supporter|tier|Tier|membership|Membership|"
    r"plugins?|Plugins?|Branding|branding|icons?|Icons?|collections|Collections|Badges|"
    r"Guest|User|Library|library|profile|Profile|client|team|Team|community|Community|"
    r"app|apps|TV app|Discord|GitHub|Patreon|has not returned|on Android"
)
WORD = re.compile(r"\bNuvio\b(?![-\w])(?!\s+(?:" + PROTECTED_NEXT + r")\b)(?!['’]s\s+(?:server|account|backend)\b)")

# String keys whose text credits Nuvio or describes the Nuvio service; never renamed.
PROTECTED_KEY = re.compile(
    r"licen[cs]e|attribution|community|membership|supporter|support_nuvio|patreon|donat|"
    r"credits|made_with|privacy|terms|server|backend|official|^auth_|reauth|sign_in|tv_login",
    re.IGNORECASE,
)

changed = {}


# "NuvioTV" (one word) is this app too, except where it names the upstream project's
# releases and installers.
TV_WORD = re.compile(r"\bNuvioTV\b(?! Top Shelf)")
TV_PROTECTED_KEY = re.compile(r"release|update|announcement|github", re.IGNORECASE)


def rename(text: str, key: str = "") -> str:
    text = text.replace("Nuvio Enhanced", NEW)
    text = WORD.sub(NEW, text)
    if not TV_PROTECTED_KEY.search(key):
        text = TV_WORD.sub(NEW, text)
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


def rebrand_strings_xml(path: Path):
    s = path.read_text(encoding="utf-8")
    count = 0

    def repl(m):
        nonlocal count
        key, body = m.group(2), m.group(3)
        if PROTECTED_KEY.search(key):
            return m.group(0)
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
    for lang, table in data.items():
        if not isinstance(table, dict):
            continue
        for key, value in table.items():
            if isinstance(value, str) and not PROTECTED_KEY.search(key):
                new = rename(value, key)
                if new != value:
                    table[key] = new
                    count += 1
    if count:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note(path, count)


# A Swift string literal (no interpolation of nested quotes) used as visible text:
# L10n fallbacks, Text("..."), .alert("..."), Label("..."), Button("..."), navigationTitle("...").
SWIFT_VISIBLE = re.compile(
    r'((?:\bText\(\s*|\.alert\(\s*|\bLabel\(\s*|\bButton\(\s*|\.navigationTitle\(\s*|'
    r'\btitle:\s*|\bsubtitle:\s*|\bmessage:\s*|\bdetail:\s*|\bfooter:\s*|'
    r'\bnotice\s*=\s*|\bupdateStatus\s*=\s*|\.unavailable\(\s*)")((?:[^"\\\n]|\\.)*)(")'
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
        if PROTECTED_KEY.search(key):
            return m.group(0)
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
            if key and PROTECTED_KEY.search(key.group(1)):
                return m.group(0)
            new = rename(m.group(2), key.group(1) if key else "update")
            count += new != m.group(2)
            return m.group(1) + new + m.group(3)

        out.append(SWIFT_VISIBLE.sub(repl, line))
    if count:
        path.write_text("\n".join(out), encoding="utf-8")
    note(path, count)


def install_art(root: Path, mapping: dict):
    """Copies the KhanFliX artwork from branding/assets over the upstream files."""
    for asset, targets in mapping.items():
        source = ASSETS / asset
        if not source.is_file():
            sys.exit(f"::error::rebrand: missing artwork branding/assets/{asset}")
        for target in targets:
            path = root / target
            if not path.is_file():
                sys.exit(f"::error::rebrand: {target} not found; upstream moved its artwork.")
            if path.read_bytes() != source.read_bytes():
                shutil.copyfile(source, path)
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


def rebrand_tvos_theme(root: Path):
    """Applies KhanFliX's Champagne Gold system AccentColor, Midnight Indigo splash, and About lockup."""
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

    replace_if_present(
        app / "Images.xcassets/SplashScreenBackground.colorset/Contents.json",
        '"red": "0.0784313725490196"',
        '"red": "0.0431372549019608"',
    )
    replace_if_present(
        app / "Images.xcassets/SplashScreenBackground.colorset/Contents.json",
        '"green": "0.0784313725490196"',
        '"green": "0.0431372549019608"',
    )
    replace_if_present(
        app / "Images.xcassets/SplashScreenBackground.colorset/Contents.json",
        '"blue": "0.0784313725490196"',
        '"blue": "0.1058823529411765"',
    )
    replace_if_present(
        app / "SplashScreen.storyboard",
        '<color alpha="1.000" blue="0.0784313725490196" green="0.0784313725490196" red="0.0784313725490196" customColorSpace="sRGB" colorSpace="custom"/>',
        '<color alpha="1.000" blue="0.1058823529411765" green="0.0431372549019608" red="0.0431372549019608" customColorSpace="sRGB" colorSpace="custom"/>',
    )

    settings_swift = app / "Sources/UI/Settings/SettingsView.swift"
    if settings_swift.is_file():
        s = settings_swift.read_text(encoding="utf-8")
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
            note(settings_swift, 1)

        old_oss = 'Text("This software uses SwiftUI, AetherEngine, MPVKit (libmpv), and Stremio-compatible catalog APIs.")'
        new_oss = 'Text("KhanFliX Edition powered by NuvioTV core (SwiftUI, AetherEngine, MPVKit, and Stremio-compatible catalog APIs).")'
        if old_oss in s:
            s = s.replace(old_oss, new_oss, 1)
            note(settings_swift, 1)

        if "case khanflixGold" in s:
            for old_def, new_def in [
                ("?? SettingsAccent.white.rawValue", "?? SettingsAccent.khanflixGold.rawValue"),
                ("SettingsAccent(rawValue: rawValue)?.color ?? SettingsAccent.white.color", "SettingsAccent(rawValue: rawValue)?.color ?? SettingsAccent.khanflixGold.color"),
                ("private var theme = SettingsAccent.white.rawValue", "private var theme = SettingsAccent.khanflixGold.rawValue"),
                ("private var bodyColor = SettingsBackground.charcoal.rawValue", "private var bodyColor = SettingsBackground.khanflix.rawValue"),
                ("SettingsBackground(rawValue: rawValue)?.color ?? SettingsBackground.charcoal.color", "SettingsBackground(rawValue: rawValue)?.color ?? SettingsBackground.khanflix.color"),
            ]:
                if old_def in s:
                    s = s.replace(old_def, new_def)
                    note(settings_swift, 1)

        settings_swift.write_text(s, encoding="utf-8")

    app_swift = app / "Sources/NuvioTVApp.swift"
    if app_swift.is_file():
        s = app_swift.read_text(encoding="utf-8")
        if settings_swift.is_file() and "case khanflixGold" in settings_swift.read_text(encoding="utf-8"):
            s2 = s.replace("SettingsBackground.charcoal.rawValue", "SettingsBackground.khanflix.rawValue")
            if s2 != s:
                app_swift.write_text(s2, encoding="utf-8")
                note(app_swift, 1)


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
    must_replace(app / "Info.plist", "<string>Nuvio TV</string>", f"<string>{NEW}</string>")
    must_replace(root / "tvosApp/TopShelf/Info.plist", "<string>NuvioTV Top Shelf</string>", f"<string>{NEW} Top Shelf</string>")
    rebrand_plist_usage(app / "Info.plist")
    rebrand_catalog_json(app / "Resources/AppLanguageCatalog.json")
    for swift in sorted((app / "Sources").rglob("*.swift")):
        rebrand_swift(swift)
    rebrand_tvos_theme(root)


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
