
import json
import re
import tomllib
import zipfile
from pathlib import Path


def empty_metadata(filename):
    """Return a consistent metadata structure for an unrecognized mod."""
    return {
        "file": filename,
        "id": None,
        "name": None,
        "version": None,
        "version_placeholder": None,
        "loader": None,
        "minecraft_version": None,
    }


def clean_version(version):
    """Separate real versions from unresolved build placeholders."""
    if version is None:
        return None, None

    version = str(version)

    if re.fullmatch(r"\$\{[^}]+\}", version):
        return None, version

    return version, None


def extract_metadata(jar_path):
    """Extract mod metadata from a JAR file."""
    jar_path = Path(jar_path)

    if not zipfile.is_zipfile(jar_path):
        return empty_metadata(jar_path.name)

    with zipfile.ZipFile(jar_path) as jar:
        files = jar.namelist()

        if "fabric.mod.json" in files:
            return extract_fabric_metadata(jar, jar_path.name)

        if "META-INF/neoforge.mods.toml" in files:
            return extract_toml_metadata(
                jar,
                "META-INF/neoforge.mods.toml",
                jar_path.name,
                "NeoForge",
            )

        if "META-INF/mods.toml" in files:
            return extract_toml_metadata(
                jar,
                "META-INF/mods.toml",
                jar_path.name,
                "Forge",
            )

        if "mcmod.info" in files:
            return extract_legacy_metadata(jar, jar_path.name)

    return empty_metadata(jar_path.name)


def extract_fabric_metadata(jar, filename):
    """Extract metadata from a Fabric mod."""
    data = json.loads(jar.read("fabric.mod.json"))

    version, placeholder = clean_version(data.get("version"))

    return {
        "file": filename,
        "id": data.get("id"),
        "name": data.get("name"),
        "version": version,
        "version_placeholder": placeholder,
        "loader": "Fabric",
        "minecraft_version": data.get("depends", {}).get("minecraft"),
    }


def extract_toml_metadata(jar, metadata_file, filename, loader):
    """Extract mod information and Minecraft requirements from TOML."""
    content = jar.read(metadata_file).decode("utf-8", errors="replace")
    data = tomllib.loads(content)

    mods = data.get("mods", [])

    if not mods:
        return empty_metadata(filename)

    mod = mods[0]

    version, placeholder = clean_version(mod.get("version"))

    minecraft_version = None
    dependencies = data.get("dependencies", {})

    # Only inspect dependencies belonging to this mod.
    dependency_group = dependencies.get(mod.get("modId"), [])

    if isinstance(dependency_group, dict):
        dependency_group = [dependency_group]

    for dependency in dependency_group:
        if dependency.get("modId") == "minecraft":
            minecraft_version = dependency.get("versionRange")
            break

    return {
        "file": filename,
        "id": mod.get("modId"),
        "name": mod.get("displayName"),
        "version": version,
        "version_placeholder": placeholder,
        "loader": loader,
        "minecraft_version": minecraft_version,
    }


def extract_legacy_metadata(jar, filename):
    """Extract metadata from older Forge mcmod.info files."""
    data = json.loads(jar.read("mcmod.info"))

    if isinstance(data, list):
        data = data[0] if data else {}

    version, placeholder = clean_version(data.get("version"))

    return {
        "file": filename,
        "id": data.get("modid"),
        "name": data.get("name"),
        "version": version,
        "version_placeholder": placeholder,
        "loader": "Forge",
        "minecraft_version": data.get("mcversion"),
    }
