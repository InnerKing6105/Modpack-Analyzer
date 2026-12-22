
import argparse
import hashlib
from pathlib import Path

from analyzer.metadata import extract_metadata
from analyzer.compatibility import analyze_compatibility
from analyzer.packwiz import inspect_packwiz
from analyzer.modrinth import (
    inspect_modrinth,
    verify_modrinth_files,
)


def find_mods_directory(pack_path):
    """Find the mods directory or accept a mods directory directly."""
    pack_path = Path(pack_path)

    if not pack_path.exists() or not pack_path.is_dir():
        raise FileNotFoundError(f"Directory not found: {pack_path}")

    if pack_path.name.lower() == "mods":
        return pack_path

    mods_path = pack_path / "mods"

    if mods_path.is_dir():
        return mods_path

    if any(
        file.is_file() and file.suffix.lower() == ".jar"
        for file in pack_path.iterdir()
    ):
        return pack_path

    raise FileNotFoundError("Could not find a mods directory or JAR files.")


def scan_mods(mods_directory):
    """Return a sorted list of JAR files."""
    mods_directory = Path(mods_directory)

    if not mods_directory.exists() or not mods_directory.is_dir():
        raise FileNotFoundError(f"Directory not found: {mods_directory}")

    mods = [
        file for file in mods_directory.iterdir()
        if file.is_file() and file.suffix.lower() == ".jar"
    ]

    return sorted(mods, key=lambda file: file.name.lower())


def calculate_sha256(file_path):
    """Calculate the SHA-256 hash of a file."""
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        while True:
            chunk = file.read(65536)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def find_duplicate_files(files):
    """Find files with identical SHA-256 hashes."""
    hashes = {}

    for file_path in files:
        file_hash = calculate_sha256(file_path)

        if file_hash not in hashes:
            hashes[file_hash] = []

        hashes[file_hash].append(Path(file_path))

    return {
        file_hash: paths
        for file_hash, paths in hashes.items()
        if len(paths) > 1
    }


def analyze_modpack(pack_path, target_minecraft=None, target_loader=None):
    """Scan a modpack and analyze its metadata and compatibility."""
    pack_path = Path(pack_path)
    mods_directory = find_mods_directory(pack_path)
    mods = scan_mods(mods_directory)

    metadata = [
        extract_metadata(mod)
        for mod in mods
    ]

    duplicates = find_duplicate_files(mods)

    compatibility = None

    if target_minecraft and target_loader:
        compatibility = analyze_compatibility(
            metadata,
            target_minecraft,
            target_loader
        )

    packwiz = inspect_packwiz(pack_path)

    return {
        "mods_directory": mods_directory,
        "mods": mods,
        "mod_count": len(mods),
        "metadata": metadata,
        "duplicates": duplicates,
        "duplicate_count": sum(
            len(paths) for paths in duplicates.values()
        ),
        "compatibility": compatibility,
        "packwiz": packwiz,
    }


def print_compatibility_report(results, target_minecraft, target_loader):
    """Print the compatibility report."""
    print("\n---------- COMPATIBILITY ----------\n")
    print(f"Target Minecraft: {target_minecraft}")
    print(f"Target loader: {target_loader}\n")

    counts = {
        "compatible": 0,
        "incompatible": 0,
        "warning": 0,
        "unknown": 0,
    }

    for result in results:
        status = result["status"]
        counts[status] += 1

        print(f"{result['name']}: {status.upper()}")
        print(f"  Loader confidence: {result['loader_confidence']}")

        if result["filename_loader"]:
            print(f"  Filename loader: {result['filename_loader']}")

        if result["filename_minecraft"]:
            print(
                f"  Filename Minecraft version: "
                f"{result['filename_minecraft']}"
            )

        for issue in result["issues"]:
            print(f"  - {issue}")

        for warning in result["warnings"]:
            print(f"  WARNING: {warning}")

        print()

    print("Compatibility summary:")
    print(f"  Compatible: {counts['compatible']}")
    print(f"  Incompatible: {counts['incompatible']}")
    print(f"  Warnings: {counts['warning']}")
    print(f"  Unknown: {counts['unknown']}")


def print_packwiz_report(packwiz):
    """Print the Packwiz inspection report."""
    print("\n---------- PACKWIZ ANALYSIS ----------\n")

    if not packwiz["valid"]:
        print("Packwiz project could not be inspected.")
        print(f"Reason: {packwiz['error']}")
        return

    print(f"Pack name: {packwiz['pack_name']}")
    print(f"Pack version: {packwiz['pack_version'] or 'Unknown'}")
    print(f"Index file: {packwiz['index_file']}")
    print(f"Indexed files: {packwiz['indexed_file_count']}")
    print(f"Mod manifests: {packwiz['manifest_count']}")
    print(f"Expected mods: {packwiz['expected_mod_count']}")
    print(f"Installed mods: {packwiz['installed_mod_count']}")

    print("\nPackwiz validation:")

    print(
        f"  Missing indexed files: "
        f"{len(packwiz['missing_indexed_files'])}"
    )

    print(
        f"  Hash mismatches: "
        f"{len(packwiz['hash_mismatches'])}"
    )

    print(
        f"  Invalid manifests: "
        f"{len(packwiz['invalid_manifests'])}"
    )

    print(
        f"  Missing installed mods: "
        f"{len(packwiz['missing_mods'])}"
    )

    print(
        f"  Unindexed installed mods: "
        f"{len(packwiz['unindexed_mods'])}"
    )

    print(
        f"  Unsupported hash algorithms: "
        f"{len(packwiz['unsupported_hashes'])}"
    )

    sections = [
        ("Missing indexed files", packwiz["missing_indexed_files"]),
        ("Hash mismatches", packwiz["hash_mismatches"]),
        ("Missing installed mods", packwiz["missing_mods"]),
        ("Unindexed installed mods", packwiz["unindexed_mods"]),
    ]

    for title, entries in sections:
        if entries:
            print(f"\n{title}:")

            for entry in entries:
                print(f"  - {entry}")

    if packwiz["invalid_manifests"]:
        print("\nInvalid manifests:")

        for entry in packwiz["invalid_manifests"]:
            print(f"  - {entry['file']}: {entry['error']}")

    if packwiz["unsupported_hashes"]:
        print("\nUnsupported hash algorithms:")

        for entry in packwiz["unsupported_hashes"]:
            print(
                f"  - {entry['file']}: {entry['algorithm']}"
            )


def print_modrinth_report(result):
    """Print the Modrinth .mrpack inspection report."""
    print("\n========== MODPACK ANALYZER ==========\n")
    print("Format: Modrinth .mrpack")

    if result["error"]:
        print(f"\nError: {result['error']}")
        return

    print(f"Pack name: {result['pack_name'] or 'Unknown'}")
    print(f"Pack version: {result['pack_version'] or 'Unknown'}")
    print(f"Format version: {result['format_version']}")
    print(
        f"Minecraft version: "
        f"{result['minecraft_version'] or 'Unknown'}"
    )
    print(f"Loader: {result['loader'] or 'Unknown'}")
    print(f"Loader version: {result['loader_version'] or 'Unknown'}")
    print(f"Mods listed: {result['mod_count']}")

    print("\n---------- MODRINTH MODS ----------\n")

    for mod in result["mods"]:
        print(f"File: {mod['filename']}")
        print(f"  Path: {mod['path']}")
        print(f"  Expected size: {mod['file_size']} bytes")
        print(f"  Manifest entry: {'VALID' if mod['valid'] else 'INVALID'}")

        print("  Hashes:")

        for algorithm, value in mod["hashes"].items():
            print(f"    {algorithm.upper()}: {value}")

        print("  Download URLs:")

        for url in mod["downloads"]:
            print(f"    {url}")

        for error in mod["errors"]:
            print(f"  ERROR: {error}")

        print()

    if result["overrides"]:
        print("---------- OVERRIDE FILES ----------\n")

        for override in result["overrides"]:
            print(f"  - {override}")

    print("\n---------- VALIDATION ----------\n")
    print(f"Invalid entries: {len(result['invalid_entries'])}")
    print(f"Duplicate paths: {len(result['duplicate_paths'])}")

    if result["invalid_entries"]:
        print("\nInvalid manifest entries:")

        for entry in result["invalid_entries"]:
            print(f"  - {entry}")

    if result["duplicate_paths"]:
        print("\nDuplicate paths:")

        for path in result["duplicate_paths"]:
            print(f"  - {path}")

    print(
        "\nManifest status: "
        f"{'VALID' if result['valid'] else 'INVALID'}"
    )

    print(
        "\nNote: Manifest validation does not verify downloaded JAR files. "
        "File hashes and sizes are checked only when the actual files "
        "are available."
    )

    print("\n======================================\n")


def print_modrinth_verification_report(verification):
    """Print the downloaded Modrinth file verification report."""
    print("\n---------- DOWNLOADED FILE VERIFICATION ----------\n")
    print(f"Directory: {verification['directory']}")

    if verification["error"]:
        print(f"Verification error: {verification['error']}")
        return False

    print(f"Files checked: {verification['checked_count']}")
    print(f"Files verified: {verification['verified_count']}")
    print(f"Missing files: {len(verification['missing_files'])}")
    print(f"Size mismatches: {len(verification['size_mismatches'])}")
    print(f"Hash mismatches: {len(verification['hash_mismatches'])}")
    print(f"Invalid manifest entries skipped: {len(verification['invalid_files'])}")

    if verification["missing_files"]:
        print("\nMissing files:")

        for filename in verification["missing_files"]:
            print(f"  - {filename}")

    if verification["size_mismatches"]:
        print("\nFile size mismatches:")

        for mismatch in verification["size_mismatches"]:
            print(f"  - {mismatch['file']}")
            print(f"    Expected: {mismatch['expected']} bytes")
            print(f"    Actual: {mismatch['actual']} bytes")

    if verification["hash_mismatches"]:
        print("\nHash mismatches:")

        for mismatch in verification["hash_mismatches"]:
            print(f"  - {mismatch['file']}")
            print(f"    Algorithm: {mismatch['algorithm'].upper()}")
            print(f"    Expected: {mismatch['expected']}")
            print(f"    Actual: {mismatch['actual']}")

    if verification["invalid_files"]:
        print("\nFiles skipped because their manifest entries are invalid:")

        for filename in verification["invalid_files"]:
            print(f"  - {filename}")

    successful = (
        not verification["missing_files"]
        and not verification["size_mismatches"]
        and not verification["hash_mismatches"]
        and not verification["invalid_files"]
    )

    print(
        "\nFile verification status: "
        f"{'PASSED' if successful else 'FAILED'}"
    )

    print("\n--------------------------------------------------\n")

    return successful


def main():
    parser = argparse.ArgumentParser(
        description="Analyze Minecraft modpacks."
    )

    parser.add_argument(
        "path",
        help="Path to a Minecraft modpack, Prism instance, mods folder, or .mrpack file."
    )

    parser.add_argument(
        "--minecraft",
        help="Minecraft version used by the modpack."
    )

    parser.add_argument(
        "--loader",
        choices=["fabric", "forge", "neoforge", "quilt"],
        help="Mod loader used by the modpack."
    )

    parser.add_argument(
        "--verify-dir",
        help="Directory containing downloaded JAR files to verify against a .mrpack manifest."
    )

    args = parser.parse_args()

    if bool(args.minecraft) != bool(args.loader):
        parser.error(
            "--minecraft and --loader must be provided together."
        )

    pack_path = Path(args.path)

    if args.verify_dir and pack_path.suffix.lower() != ".mrpack":
        parser.error("--verify-dir can only be used with a .mrpack file.")

    if pack_path.suffix.lower() == ".mrpack":
        result = inspect_modrinth(pack_path)
        print_modrinth_report(result)

        if not result["valid"]:
            return 1

        if args.verify_dir:
            verification = verify_modrinth_files(
                result,
                args.verify_dir
            )

            verification_passed = print_modrinth_verification_report(
                verification
            )

            return 0 if verification_passed else 1

        return 0

    try:
        results = analyze_modpack(
            args.path,
            args.minecraft,
            args.loader
        )

    except (FileNotFoundError, PermissionError) as error:
        parser.exit(1, f"Error: {error}\n")

    print("\n========== MODPACK ANALYZER ==========\n")
    print(f"Mods directory: {results['mods_directory']}")
    print(f"Mods detected: {results['mod_count']}")
    print(f"Duplicate files: {results['duplicate_count']}")

    print("\n---------- MOD INFORMATION ----------\n")

    for mod in results["metadata"]:
        print(f"File: {mod['file']}")
        print(f"  Name: {mod['name'] or 'Unknown'}")
        print(f"  ID: {mod['id'] or 'Unknown'}")

        version = mod["version"] or "Unknown"

        if mod.get("version_placeholder"):
            version += f" (placeholder: {mod['version_placeholder']})"

        print(f"  Version: {version}")
        print(f"  Loader: {mod['loader'] or 'Unknown'}")
        print(
            f"  Minecraft: {mod['minecraft_version'] or 'Unknown'}"
        )
        print()

    if results["compatibility"] is not None:
        print_compatibility_report(
            results["compatibility"],
            args.minecraft,
            args.loader
        )

    else:
        print(
            "\nCompatibility analysis skipped. "
            "Provide --minecraft and --loader to enable it."
        )

    if results["packwiz"] is not None:
        print_packwiz_report(results["packwiz"])

    else:
        print("\nNo Packwiz project detected.")

    if results["duplicates"]:
        print("\nDuplicate files found:")

        for paths in results["duplicates"].values():
            print("\nIdentical files:")

            for path in paths:
                print(f"  - {path.name}")

    else:
        print("\nNo identical mod files detected.")

    print("\n======================================\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
