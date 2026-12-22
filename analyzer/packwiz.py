
import hashlib
import tomllib
from pathlib import Path


SUPPORTED_HASHES = {
    "md5",
    "sha1",
    "sha256",
    "sha512",
}


def calculate_file_hash(file_path, algorithm):
    """Calculate a file hash using the requested algorithm."""
    if algorithm not in SUPPORTED_HASHES:
        return None

    hasher = hashlib.new(algorithm)

    with open(file_path, "rb") as file:
        while True:
            chunk = file.read(65536)

            if not chunk:
                break

            hasher.update(chunk)

    return hasher.hexdigest()


def load_toml(file_path):
    """Load a TOML file and return its contents."""
    with open(file_path, "rb") as file:
        return tomllib.load(file)


def safe_path(root, relative_path):
    """Resolve a relative path while preventing directory traversal."""
    root = Path(root).resolve()
    target = (root / relative_path).resolve()

    if target != root and root not in target.parents:
        raise ValueError(f"Unsafe path in Packwiz index: {relative_path}")

    return target


def inspect_manifest(manifest_path):
    """Read and validate an individual Packwiz mod manifest."""
    try:
        data = load_toml(manifest_path)

    except (OSError, tomllib.TOMLDecodeError) as error:
        return {
            "valid": False,
            "filename": None,
            "name": manifest_path.name,
            "error": str(error),
        }

    download = data.get("download", {})

    filename = data.get("filename")
    name = data.get("name") or manifest_path.stem

    if not isinstance(filename, str) or not filename.strip():
        return {
            "valid": False,
            "filename": None,
            "name": name,
            "error": "Manifest is missing a valid filename.",
        }

    if (
        Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or filename in (".", "..")
    ):
        return {
            "valid": False,
            "filename": filename,
            "name": name,
            "error": "Manifest filename must be a simple filename.",
        }

    if not isinstance(download, dict):
        return {
            "valid": False,
            "filename": filename,
            "name": name,
            "error": "Manifest download section is invalid.",
        }

    return {
        "valid": True,
        "filename": filename,
        "name": name,
        "side": data.get("side", "unknown"),
        "download_url": download.get("url"),
        "hash_format": download.get("hash-format"),
        "hash": download.get("hash"),
        "error": None,
    }


def inspect_packwiz(pack_path):
    """Inspect a Packwiz project and compare its index with installed mods."""
    pack_path = Path(pack_path)

    if pack_path.name.lower() == "mods":
        pack_path = pack_path.parent

    pack_file = pack_path / "pack.toml"

    if not pack_file.is_file():
        return None

    try:
        pack_data = load_toml(pack_file)

    except (OSError, tomllib.TOMLDecodeError) as error:
        return {
            "valid": False,
            "error": f"Could not read pack.toml: {error}",
        }

    index_info = pack_data.get("index", {})

    if not isinstance(index_info, dict):
        return {
            "valid": False,
            "error": "Packwiz index configuration is invalid.",
        }

    index_filename = index_info.get("file", "index.toml")

    if not isinstance(index_filename, str):
        return {
            "valid": False,
            "error": "Packwiz index filename is invalid.",
        }

    try:
        index_path = safe_path(pack_path, index_filename)

    except ValueError as error:
        return {
            "valid": False,
            "error": str(error),
        }

    if not index_path.is_file():
        return {
            "valid": False,
            "error": f"Packwiz index not found: {index_filename}",
        }

    try:
        index_data = load_toml(index_path)

    except (OSError, tomllib.TOMLDecodeError) as error:
        return {
            "valid": False,
            "error": f"Could not read Packwiz index: {error}",
        }

    indexed_files = index_data.get("files", [])

    if not isinstance(indexed_files, list):
        return {
            "valid": False,
            "error": "Packwiz index has an invalid files section.",
        }

    missing_indexed_files = []
    hash_mismatches = []
    unsupported_hashes = []
    manifests = []
    invalid_manifests = []

    for entry in indexed_files:
        if not isinstance(entry, dict):
            invalid_manifests.append({
                "file": "Unknown",
                "error": "Invalid index entry.",
            })
            continue

        relative_path = entry.get("file")

        if not isinstance(relative_path, str) or not relative_path:
            invalid_manifests.append({
                "file": "Unknown",
                "error": "Index entry is missing a valid file path.",
            })
            continue

        try:
            file_path = safe_path(pack_path, relative_path)

        except ValueError:
            invalid_manifests.append({
                "file": relative_path,
                "error": "Unsafe path in index.",
            })
            continue

        if not file_path.is_file():
            missing_indexed_files.append(relative_path)
            continue

        algorithm = entry.get(
            "hash-format",
            index_data.get("hash-format")
        )
        expected_hash = entry.get("hash")

        if algorithm and expected_hash:
            actual_hash = calculate_file_hash(file_path, algorithm)

            if actual_hash is None:
                unsupported_hashes.append({
                    "file": relative_path,
                    "algorithm": algorithm,
                })

            elif actual_hash.lower() != str(expected_hash).lower():
                hash_mismatches.append(relative_path)

        if (
            entry.get("metafile") is True
            and relative_path.lower().endswith(".pw.toml")
        ):
            manifest = inspect_manifest(file_path)
            manifest["manifest_path"] = relative_path

            if manifest["valid"]:
                manifests.append(manifest)
            else:
                invalid_manifests.append({
                    "file": relative_path,
                    "error": manifest["error"],
                })

    mods_directory = pack_path / "mods"

    installed_mods = set()

    if mods_directory.is_dir():
        installed_mods = {
            file.name
            for file in mods_directory.iterdir()
            if file.is_file() and file.suffix.lower() == ".jar"
        }

    expected_mods = {
        manifest["filename"]
        for manifest in manifests
    }

    missing_mods = sorted(expected_mods - installed_mods)
    unindexed_mods = sorted(installed_mods - expected_mods)

    return {
        "valid": True,
        "pack_name": pack_data.get("name", pack_path.name),
        "pack_version": pack_data.get("version"),
        "pack_format": pack_data.get("pack-format"),
        "index_file": index_filename,
        "indexed_file_count": len(indexed_files),
        "manifest_count": len(manifests),
        "manifests": manifests,
        "missing_indexed_files": sorted(missing_indexed_files),
        "hash_mismatches": sorted(hash_mismatches),
        "unsupported_hashes": unsupported_hashes,
        "invalid_manifests": invalid_manifests,
        "installed_mod_count": len(installed_mods),
        "expected_mod_count": len(expected_mods),
        "missing_mods": missing_mods,
        "unindexed_mods": unindexed_mods,
    }
