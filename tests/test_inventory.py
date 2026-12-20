from wincare.conflicts import find_conflicts, normalize_name
from wincare.domain import InstalledApplication, Observation, ScanSource, app_uid
from wincare.inventory import apply_updates, merge_inventory


def listed(name, package_id, version, source=None):
    return InstalledApplication(
        display_name=name, package_id=package_id, installed_version=version,
        source=ScanSource.WINGET if source else ScanSource.NONE,
        observations=[Observation(ScanSource.WINGET, package_id, source)],
    )


def registry(name, version, publisher="Vendor"):
    return InstalledApplication(
        display_name=name, installed_version=version, publisher=publisher,
        source=ScanSource.REGISTRY, observations=[Observation(ScanSource.REGISTRY)],
    )


def test_registry_entries_enrich_winget_rows_instead_of_duplicating_them():
    winget_rows = [
        listed("Example Editor", "Example.Editor", "1.0", "winget"),
        listed("Very Long Application N…", "ARP\\Machine\\X64\\Long", "3.1"),
        listed("Drifting Version", "Vendor.Drift", "2.0", "winget"),
    ]
    registry_rows = [
        registry("Example Editor", "1.0"),
        registry("Very Long Application Name Deluxe", "3.1"),
        registry("Drifting Version", "2.0.0.17"),
        registry("Registry Only Tool", "5.0"),
    ]

    merged = merge_inventory(winget_rows, registry_rows)

    assert [app.display_name for app in merged] == [
        "Drifting Version", "Example Editor", "Registry Only Tool",
        "Very Long Application Name Deluxe",
    ]
    assert all(app.publisher == "Vendor" for app in merged)
    assert merged[1].uncertainty == "WinGet erkannt; Registry bestätigt"
    assert winget_rows[0].publisher is None


def test_updates_come_from_upgrade_list_and_respect_pins():
    apps = [
        listed("Editor", "Example.Editor", "1.0", "winget"),
        listed("Pinned", "Example.Pinned", "1.0", "winget"),
        listed("Local", "ARP\\User\\X64\\Local", "1.0"),
    ]
    upgrade = listed("Editor", "Example.Editor", "1.0", "winget")
    upgrade.available_version = "1.5"

    apply_updates(apps, [upgrade], {"example.pinned"})

    assert apps[0].update_available and apps[0].available_version == "1.5"
    assert apps[1].pinned and not apps[1].update_available
    assert not apps[2].update_available


def test_normalize_name_strips_versions_architecture_and_brackets():
    assert normalize_name("7-Zip 23.01 (x64)") == normalize_name("7-Zip 22.01")
    assert normalize_name("Python 3.12.4 (64-bit)") == "python"
    assert normalize_name("Notepad++ (64-bit x64)") == "notepad++"
    assert normalize_name("Python Launcher") != normalize_name("Python 3.12.4")


def test_conflicts_cover_sources_versions_and_duplicates():
    store = listed("Spotify", "9NCBCSZSJRSB", "1.2", "msstore")
    winget = listed("Spotify", "Spotify.Spotify", "1.2", "winget")
    old_python = listed("Python 3.11.9 (64-bit)", "Python.Python.3.11", "3.11.9", "winget")
    new_python = listed("Python 3.12.4 (64-bit)", "Python.Python.3.12", "3.12.4", "winget")
    user = listed("Tool", "ARP\\User\\X64\\Tool", "2.0")
    machine = listed("Tool", "ARP\\Machine\\X64\\Tool", "2.0")
    runtime_a = listed("Microsoft Visual C++ 2015-2022 Redistributable (x64)", "VC.x64", "14.4")
    runtime_b = listed("Microsoft Visual C++ 2015-2022 Redistributable (x86)", "VC.x86", "14.4")
    single = listed("Editor", "Example.Editor", "1.0", "winget")

    conflicts = {
        item.key: item for item in find_conflicts([
            store, winget, old_python, new_python, user, machine, runtime_a, runtime_b, single,
        ])
    }

    assert set(conflicts) == {"spotify", "python", "tool"}
    assert conflicts["spotify"].kind == "sources"
    assert conflicts["spotify"].keep == app_uid(winget)
    assert "WinGet" in conflicts["spotify"].recommendation
    assert conflicts["python"].kind == "versions"
    assert conflicts["python"].keep == app_uid(new_python)
    assert conflicts["tool"].kind == "duplicate"
