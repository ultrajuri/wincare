"""Assemble an MSIX layout around the PyInstaller output for Microsoft Store submission.

The Store re-signs MSIX packages with a Microsoft certificate, so users get no
SmartScreen warning. Identity values must match the app reserved in Partner
Center; they come from repository variables and default to development values.

Usage: python packaging/make_msix_layout.py X.Y.Z [DIST_DIR]
Env:   STORE_IDENTITY_NAME, STORE_PUBLISHER, STORE_PUBLISHER_DISPLAY_NAME
Needs: dist/WinCare (PyInstaller output), build/assets (packaging/make_assets.py)
"""

import os
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parents[1]

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap rescap">
  <Identity Name={name} Publisher={publisher} Version={version} ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>WinCare</DisplayName>
    <PublisherDisplayName>{publisher_display}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop"
      MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="de-DE" />
  </Resources>
  <Applications>
    <Application Id="WinCare" Executable="WinCare\\WinCare.exe"
      EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="WinCare"
        Description="Lokaler Windows-App-Manager: Updates, Konflikte und Deinstallation über WinGet"
        BackgroundColor="transparent"
        Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png" />
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def main() -> None:
    version = sys.argv[1]
    dist = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "dist"
    layout = ROOT / "build" / "msix"
    shutil.rmtree(layout, ignore_errors=True)
    shutil.copytree(dist / "WinCare", layout / "WinCare")
    shutil.copytree(ROOT / "build" / "assets", layout / "Assets")
    publisher_display = os.environ.get("STORE_PUBLISHER_DISPLAY_NAME") or "WinCare contributors"
    manifest = MANIFEST.format(
        name=quoteattr(os.environ.get("STORE_IDENTITY_NAME") or "WinCare.Development"),
        publisher=quoteattr(os.environ.get("STORE_PUBLISHER") or "CN=WinCare Development"),
        # The Store requires the fourth version component to be 0.
        version=quoteattr(f"{version}.0"),
        publisher_display=escape(publisher_display),
    )
    (layout / "AppxManifest.xml").write_text(manifest, encoding="utf-8")
    print(f"MSIX layout written to {layout}")


if __name__ == "__main__":
    main()
