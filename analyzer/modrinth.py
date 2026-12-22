
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath


SUPPORTED_HASHES = {
    "sha1": 40,
    "sha512": 128,
}


def safe_archive_path(path):
    """Check that a manifest path stays inside the archive."""
    if not isinstance(path, str) or not path:
        return False

    if "\\" in path:
        return False

    archive_path = PurePosixPath(path)

    if archive_path.is_absolute():
        return False

    if ".." in archive_path.parts:
        return False

    return True


def inspect_modrinth(pack_path):
    """Inspect and validate a Modrinth .mrpack archive."""
    result = {
        "valid": False,
        "error": None,
        "pack_name": None,
        "pack_version": None,
        "minecraft_version": None,
        "loader": None,
        "loader_version": None,
        "mod_count": 0,
        "mods": [],
        "overrides": [],
        "invalid_entries": [],
        "duplicate_paths": [],
        "format_version": None,
    }

    try:
        with zipfile.ZipFile(pack_path, "r") as archive:
            if "modrinth.index.json" not in archive.namelist():
                result["error"] = "Missing modrinth.index.json."
                return result

            try:
                manifest = json.loads(
                    archive.read("modrinth.index.json")
                )
            except (json.JSONDecodeError, UnicodeDecodeError):
                result["error"] = "The Modrinth manifest is invalid JSON."
                return result

            if not isinstance(manifest, dict):
                result["error"] = "The Modrinth manifest must be a JSON object."
                return result

            result["format_version"] = manifest.get("formatVersion")
            result["pack_name"] = manifest.get("name")
            result["pack_version"] = manifest.get("versionId")

            if manifest.get("game") != "minecraft":
                result["error"] = "This archive is not a Minecraft modpack."
                return result

            if manifest.get("formatVersion") != 1:
                result["error"] = "Unsupported Modrinth format version."
                return result

            dependencies = manifest.get("dependencies", {})

            if not isinstance(dependencies, dict):
                result["error"] = "Invalid dependencies section."
                return result

            result["minecraft_version"] = dependencies.get("minecraft")

            loader_names = [
                "neoforge",
                "forge",
                "fabric-loader",
                "quilt-loader",
            ]

            for loader_name in loader_names:
                if loader_name in dependencies:
                    result["loader"] = loader_name
                    result["loader_version"] = dependencies[loader_name]
                    break

            files = manifest.get("files", [])

            if not isinstance(files, list):
                result["error"] = "The files section must be a list."
                return result

            seen_paths = set()

            for index, entry in enumerate(files):
                if not isinstance(entry, dict):
                    result["invalid_entries"].append({
                        "entry": index,
                        "error": "Entry must be a JSON object.",
                    })
                    continue

                path = entry.get("path")

                if not safe_archive_path(path):
                    result["invalid_entries"].append({
                        "entry": index,
                        "error": "Invalid or unsafe file path.",
                    })
                    continue

                if path in seen_paths:
                    result["duplicate_paths"].append(path)
                else:
                    seen_paths.add(path)

                errors = []
                hashes = entry.get("hashes", {})

                if not isinstance(hashes, dict):
                    errors.append("Hashes must be an object.")
                    hashes = {}

                for algorithm, expected_hash in hashes.items():
                    if algorithm not in SUPPORTED_HASHES:
                        errors.append(
                            f"Unsupported hash algorithm: {algorithm}"
                        )
                        continue

                    if (
                        not isinstance(expected_hash, str)
                        or len(expected_hash) != SUPPORTED_HASHES[algorithm]
                        or any(
                            character not in "0123456789abcdefABCDEF"
                            for character in expected_hash
                        )
                    ):
                        errors.append(
                            f"Invalid {algorithm.upper()} hash."
                        )

                downloads = entry.get("downloads", [])

                if not isinstance(downloads, list) or not downloads:
                    errors.append("No download URL provided.")
                    downloads = []
                else:
                    for url in downloads:
                        if (
                            not isinstance(url, str)
                            or not url.startswith("https://")
                        ):
                            errors.append("Invalid or insecure download URL.")
                            break

                file_size = entry.get("fileSize")

                if (
                    not isinstance(file_size, int)
                    or isinstance(file_size, bool)
                    or file_size < 0
                ):
                    errors.append("Invalid file size.")

                result["mods"].append({
                    "path": path,
                    "filename": PurePosixPath(path).name,
                    "hashes": hashes,
                    "downloads": downloads,
                    "file_size": file_size,
                    "env": entry.get("env", {}),
                    "valid": not errors,
                    "errors": errors,
                })

                if errors:
                    result["invalid_entries"].append({
                        "entry": index,
                        "path": path,
                        "error": "; ".join(errors),
                    })

            result["mod_count"] = len(result["mods"])

            result["overrides"] = sorted({
                name.split("/", 1)[1]
                for name in archive.namelist()
                if name.startswith("overrides/")
                and name != "overrides/"
                and "/" in name[len("overrides/"):]
            })

            result["valid"] = not (
                result["invalid_entries"]
                or result["duplicate_paths"]
            )

            return result

    except (zipfile.BadZipFile, OSError, PermissionError) as error:
        result["error"] = str(error)
        return result


def calculate_file_hash(file_path, algorithm):
    """Calculate a file hash using the requested algorithm."""
    if algorithm not in SUPPORTED_HASHES:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}")

    hasher = hashlib.new(algorithm)

    with open(file_path, "rb") as file:
        while True:
            chunk = file.read(65536)

            if not chunk:
                break

            hasher.update(chunk)

    return hasher.hexdigest()


def verify_modrinth_files(pack_result, mods_directory):
    """Verify downloaded JARs against a Modrinth manifest."""
    verification = {
        "directory": str(mods_directory),
        "error": None,
        "checked_count": 0,
        "verified_count": 0,
        "missing_files": [],
        "size_mismatches": [],
        "hash_mismatches": [],
        "invalid_files": [],
    }

    root = Path(mods_directory)

    if not root.exists() or not root.is_dir():
        verification["error"] = (
            f"Verification directory does not exist: {root}"
        )
        return verification

    for mod in pack_result["mods"]:
        if not mod["valid"]:
            verification["invalid_files"].append(mod["filename"])
            continue

        relative_path = Path(*PurePosixPath(mod["path"]).parts)
        file_path = root / relative_path

        # Also support directories containing only the JAR files.
        if not file_path.is_file():
            file_path = root / mod["filename"]

        if not file_path.is_file():
            verification["missing_files"].append(mod["filename"])
            continue

        verification["checked_count"] += 1
        file_passed = True

        actual_size = file_path.stat().st_size

        if actual_size != mod["file_size"]:
            verification["size_mismatches"].append({
                "file": mod["filename"],
                "expected": mod["file_size"],
                "actual": actual_size,
            })
            file_passed = False

        for algorithm, expected_hash in mod["hashes"].items():
            if algorithm not in SUPPORTED_HASHES:
                continue

            actual_hash = calculate_file_hash(file_path, algorithm)

            if actual_hash.lower() != expected_hash.lower():
                verification["hash_mismatches"].append({
                    "file": mod["filename"],
                    "algorithm": algorithm,
                    "expected": expected_hash,
                    "actual": actual_hash,
                })
                file_passed = False

        if file_passed:
            verification["verified_count"] += 1

    return verification
