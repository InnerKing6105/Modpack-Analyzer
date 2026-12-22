
from analyzer.compatibility import (
    check_version_range,
    normalize_loader,
    check_mod_compatibility,
    get_filename_hints,
)


def test_normalize_loader():
    assert normalize_loader("neoforge") == "NeoForge"
    assert normalize_loader("NeoForge") == "NeoForge"
    assert normalize_loader("forge") == "Forge"
    assert normalize_loader("fabric") == "Fabric"
    assert normalize_loader(None) is None


def test_version_comparison():
    assert check_version_range("1.21.1", "[1.21.1,)")
    assert check_version_range("1.21.1", "[1.21,1.22)")
    assert check_version_range("1.21.1", "[1.21.1,1.22)")
    assert not check_version_range("1.20.1", "[1.21.1,)")
    assert not check_version_range("1.22", "[1.21,1.22)")
    assert check_version_range("1.21.1", "[1.21.1]")
    assert not check_version_range("1.21.2", "[1.21.1]")


def test_unknown_version_requirement():
    assert check_version_range("1.21.1", None) is None
    assert check_version_range("1.21.1", "not-a-version") is None


def test_filename_hints():
    hints = get_filename_hints(
        "balm-neoforge-1.21.1-21.0.68.jar"
    )

    assert hints["loader"] == "NeoForge"
    assert hints["minecraft_version"] == "1.21.1"


def test_compatible_mod():
    mod = {
        "file": "example-neoforge-1.21.1.jar",
        "name": "Example Mod",
        "loader": "NeoForge",
        "minecraft_version": "[1.21.1,1.22)",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "compatible"
    assert result["issues"] == []
    assert result["warnings"] == []


def test_incompatible_loader():
    mod = {
        "file": "example-fabric-1.21.1.jar",
        "name": "Example Mod",
        "loader": "Fabric",
        "minecraft_version": "[1.21.1,)",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "incompatible"
    assert any("Loader mismatch" in issue for issue in result["issues"])


def test_incompatible_minecraft():
    mod = {
        "file": "example-neoforge-1.20.1.jar",
        "name": "Example Mod",
        "loader": "NeoForge",
        "minecraft_version": "[1.20.1,1.21)",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "incompatible"
    assert any("does not satisfy" in issue for issue in result["issues"])


def test_unknown_compatibility():
    mod = {
        "file": "example.jar",
        "name": "Example Mod",
        "loader": "NeoForge",
        "minecraft_version": None,
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "unknown"
    assert any("unknown" in issue.lower() for issue in result["issues"])


def test_neoforge_filename_overrides_uncertain_forge_metadata():
    mod = {
        "file": "mezz_config-1.21.1-neoforge-0.7.6-standalone.jar",
        "name": "MezzConfig",
        "loader": "Forge",
        "minecraft_version": "1.21.1",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "warning"
    assert result["filename_loader"] == "NeoForge"
    assert result["loader_confidence"] == "medium"
    assert result["issues"] == []


def test_filename_conflict_creates_warning():
    mod = {
        "file": "jei-1.21.1-neoforge-19.76.1.484.jar",
        "name": "Just Enough Items",
        "loader": "NeoForge",
        "minecraft_version": "[1.21,1.21.1)",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "warning"
    assert result["issues"] == []
    assert any("filename suggests" in warning for warning in result["warnings"])


def test_confirmed_minecraft_mismatch():
    mod = {
        "file": "example-neoforge-1.20.1.jar",
        "name": "Example Mod",
        "loader": "NeoForge",
        "minecraft_version": "[1.19,1.20)",
    }

    result = check_mod_compatibility(mod, "1.21.1", "neoforge")

    assert result["status"] == "incompatible"
    assert result["issues"]
    assert not result["warnings"]
