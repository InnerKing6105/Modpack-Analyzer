
import re


def normalize_loader(loader):
    """Normalize loader names for comparison."""
    if not loader:
        return None

    loader = loader.lower().replace("-", "").replace("_", "").strip()

    aliases = {
        "neoforge": "NeoForge",
        "forge": "Forge",
        "fabric": "Fabric",
        "quilt": "Quilt",
    }

    return aliases.get(loader)


def parse_version(version):
    """Convert a numeric version into a tuple."""
    if not version:
        return None

    version = str(version).strip()

    if not re.fullmatch(r"\d+(?:\.\d+)*", version):
        return None

    return tuple(int(part) for part in version.split("."))


def compare_versions(first, second):
    """Compare two numeric versions."""
    first_version = parse_version(first)
    second_version = parse_version(second)

    if first_version is None or second_version is None:
        return None

    length = max(len(first_version), len(second_version))

    first_version += (0,) * (length - len(first_version))
    second_version += (0,) * (length - len(second_version))

    if first_version < second_version:
        return -1

    if first_version > second_version:
        return 1

    return 0


def check_version_range(target, requirement):
    """Check a Minecraft version against a Maven-style version range."""
    if not target or not requirement:
        return None

    requirement = str(requirement).strip()

    # Handle exact versions.
    if not requirement.startswith(("[", "(")):
        comparison = compare_versions(target, requirement)
        return comparison == 0 if comparison is not None else None

    # Handle ranges such as [1.21,1.22) and [1.21,).
    match = re.fullmatch(
        r"(\[|\()\s*([^,]*)\s*,\s*([^)\]]*)\s*(\]|\))",
        requirement
    )

    if not match:
        # Handle a single bracketed version, such as [1.21.1].
        exact = re.fullmatch(
            r"\[\s*(\d+(?:\.\d+)*)\s*\]",
            requirement
        )

        if exact:
            comparison = compare_versions(target, exact.group(1))
            return comparison == 0 if comparison is not None else None

        return None

    lower_bracket, lower, upper, upper_bracket = match.groups()

    if lower:
        comparison = compare_versions(target, lower)

        if comparison is None:
            return None

        if comparison < 0:
            return False

        if comparison == 0 and lower_bracket == "(":
            return False

    if upper:
        comparison = compare_versions(target, upper)

        if comparison is None:
            return None

        if comparison > 0:
            return False

        if comparison == 0 and upper_bracket == ")":
            return False

    return True


def get_filename_hints(filename):
    """Extract possible loader and Minecraft version hints from a JAR filename."""
    filename = str(filename).lower()

    loader_match = re.search(
        r"(?:^|[-_.])(neoforge|forge|fabric|quilt)(?:[-_.]|$)",
        filename
    )

    filename_loader = None

    if loader_match:
        filename_loader = normalize_loader(loader_match.group(1))

    version_match = re.search(
        r"(?<!\d)(1\.\d+(?:\.\d+)?)(?!\d)",
        filename
    )

    filename_minecraft = None

    if version_match:
        filename_minecraft = version_match.group(1)

    return {
        "loader": filename_loader,
        "minecraft_version": filename_minecraft,
    }


def determine_loader(mod):
    """Determine loader and confidence using metadata and filename evidence."""
    metadata_loader = normalize_loader(mod.get("loader"))
    filename_hints = get_filename_hints(mod.get("file", ""))

    filename_loader = filename_hints["loader"]

    # Explicit Fabric or NeoForge metadata is strong evidence.
    if metadata_loader in ("Fabric", "NeoForge"):
        return metadata_loader, "high", []

    # Generic Forge-style metadata is not definitive.
    if metadata_loader == "Forge":
        if filename_loader:
            if filename_loader == "NeoForge":
                return (
                    "NeoForge",
                    "medium",
                    ["Loader inferred from the filename; metadata uses Forge-style format."]
                )

            if filename_loader == "Forge":
                return (
                    "Forge",
                    "medium",
                    ["Loader inferred partly from the filename."]
                )

            return (
                filename_loader,
                "medium",
                ["Loader inferred from the filename; verify the mod's supported loader."]
            )

        return (
            "Forge",
            "low",
            ["Forge-style metadata does not conclusively establish loader compatibility."]
        )

    # Use filename evidence if metadata has no recognized loader.
    if filename_loader:
        return (
            filename_loader,
            "medium",
            ["Loader inferred from the filename rather than confirmed metadata."]
        )

    return None, "low", []


def check_mod_compatibility(mod, target_minecraft, target_loader):
    """Check a mod against the modpack's target Minecraft version and loader."""
    issues = []
    warnings = []

    filename_hints = get_filename_hints(mod.get("file", ""))

    mod_loader, loader_confidence, loader_warnings = determine_loader(mod)
    target_loader = normalize_loader(target_loader)

    warnings.extend(loader_warnings)

    # Check loader compatibility.
    if mod_loader is None or target_loader is None:
        issues.append("Loader compatibility is unknown.")

    elif mod_loader != target_loader:
        message = (
            f"Loader mismatch: mod appears to target {mod_loader}, "
            f"but the modpack uses {target_loader}."
        )

        if loader_confidence == "high":
            issues.append(message)
        else:
            warnings.append(
                message + " The loader evidence is not conclusive."
            )

    # Check Minecraft version compatibility.
    requirement = mod.get("minecraft_version")
    filename_version = filename_hints["minecraft_version"]

    if not target_minecraft or not requirement:
        issues.append("Minecraft version compatibility is unknown.")

        if filename_version == target_minecraft:
            warnings.append(
                "The filename suggests the target Minecraft version, "
                "but the mod metadata does not confirm compatibility."
            )

    else:
        compatible = check_version_range(
            target_minecraft,
            requirement
        )

        if compatible is False:
            if filename_version == target_minecraft:
                warnings.append(
                    f"Metadata excludes Minecraft {target_minecraft}, "
                    "but the filename suggests a build for that version. "
                    "Verify the mod before treating it as incompatible."
                )
            else:
                issues.append(
                    f"Minecraft {target_minecraft} does not satisfy "
                    f"the requirement {requirement}."
                )

        elif compatible is None:
            issues.append(
                f"Could not interpret Minecraft requirement: {requirement}."
            )

    # Determine the final status.
    if any(
        "mismatch" in issue or "does not satisfy" in issue
        for issue in issues
    ):
        status = "incompatible"

    elif warnings:
        status = "warning"

    elif issues:
        status = "unknown"

    else:
        status = "compatible"

    return {
        "file": mod.get("file", "Unknown"),
        "name": mod.get("name") or mod.get("id") or mod.get("file", "Unknown"),
        "status": status,
        "issues": issues,
        "warnings": warnings,
        "loader_confidence": loader_confidence,
        "filename_loader": filename_hints["loader"],
        "filename_minecraft": filename_version,
    }


def analyze_compatibility(mods, target_minecraft, target_loader):
    """Analyze compatibility for every mod."""
    return [
        check_mod_compatibility(mod, target_minecraft, target_loader)
        for mod in mods
    ]
