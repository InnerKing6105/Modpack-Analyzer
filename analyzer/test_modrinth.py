from analyzer.modrinth import verify_modrinth_files
import json
import zipfile

from analyzer.modrinth import inspect_modrinth, safe_archive_path


def create_mrpack(tmp_path, manifest=None, files=None):
    """Create a small test .mrpack archive."""
    pack_path = tmp_path / "test.mrpack"

    with zipfile.ZipFile(pack_path, "w") as archive:
        if manifest is not None:
            archive.writestr(
                "modrinth.index.json",
                json.dumps(manifest)
            )

        for filename, content in (files or {}).items():
            archive.writestr(filename, content)

    return pack_path


def sample_manifest():
    return {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0.0",
        "name": "Test Pack",
        "files": [
            {
                "path": "mods/example.jar",
                "hashes": {
                    "sha1": "a" * 40,
                    "sha512": "b" * 128,
                },
                "downloads": [
                    "https://example.com/example.jar"
                ],
                "fileSize": 12345,
                "env": {
                    "client": "required",
                    "server": "required",
                },
            }
        ],
        "dependencies": {
            "minecraft": "1.21.1",
            "neoforge": "21.1.268",
        },
    }


def test_safe_archive_path():
    assert safe_archive_path("mods/example.jar")
    assert safe_archive_path("config/example.json")


def test_reject_unsafe_archive_paths():
    assert not safe_archive_path("../outside.jar")
    assert not safe_archive_path("/outside.jar")
    assert not safe_archive_path("mods\\outside.jar")
    assert not safe_archive_path("")


def test_inspect_valid_modrinth_pack(tmp_path):
    pack_path = create_mrpack(tmp_path, sample_manifest())

    result = inspect_modrinth(pack_path)

    assert result["valid"] is True
    assert result["pack_name"] == "Test Pack"
    assert result["pack_version"] == "1.0.0"
    assert result["minecraft_version"] == "1.21.1"
    assert result["loader"] == "neoforge"
    assert result["loader_version"] == "21.1.268"
    assert result["mod_count"] == 1
    assert result["mods"][0]["filename"] == "example.jar"
    assert result["mods"][0]["valid"] is True


def test_detect_missing_manifest(tmp_path):
    pack_path = create_mrpack(tmp_path)

    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["error"] == "Missing modrinth.index.json."


def test_detect_invalid_json(tmp_path):
    pack_path = tmp_path / "invalid.mrpack"

    with zipfile.ZipFile(pack_path, "w") as archive:
        archive.writestr("modrinth.index.json", "{invalid json")

    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert "invalid JSON" in result["error"]


def test_detect_wrong_game(tmp_path):
    manifest = sample_manifest()
    manifest["game"] = "other"

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert "not a Minecraft modpack" in result["error"]


def test_detect_unsupported_format(tmp_path):
    manifest = sample_manifest()
    manifest["formatVersion"] = 2

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert "Unsupported" in result["error"]


def test_detect_invalid_hash(tmp_path):
    manifest = sample_manifest()
    manifest["files"][0]["hashes"]["sha1"] = "invalid"

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["invalid_entries"]


def test_detect_insecure_download_url(tmp_path):
    manifest = sample_manifest()
    manifest["files"][0]["downloads"] = [
        "http://example.com/example.jar"
    ]

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["invalid_entries"]


def test_detect_missing_download_url(tmp_path):
    manifest = sample_manifest()
    manifest["files"][0]["downloads"] = []

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["invalid_entries"]


def test_detect_invalid_file_size(tmp_path):
    manifest = sample_manifest()
    manifest["files"][0]["fileSize"] = -1

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["invalid_entries"]


def test_detect_unsafe_manifest_path(tmp_path):
    manifest = sample_manifest()
    manifest["files"][0]["path"] = "../outside.jar"

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["invalid_entries"]


def test_detect_duplicate_paths(tmp_path):
    manifest = sample_manifest()
    duplicate = dict(manifest["files"][0])
    manifest["files"].append(duplicate)

    pack_path = create_mrpack(tmp_path, manifest)
    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["duplicate_paths"] == ["mods/example.jar"]


def test_read_overrides(tmp_path):
    pack_path = create_mrpack(
        tmp_path,
        sample_manifest(),
        {"overrides/config/example.json": "{}"},
    )

    result = inspect_modrinth(pack_path)

    assert result["overrides"] == ["config/example.json"]


def test_detect_invalid_archive(tmp_path):
    pack_path = tmp_path / "broken.mrpack"
    pack_path.write_text("not a zip file")

    result = inspect_modrinth(pack_path)

    assert result["valid"] is False
    assert result["error"] is not None

import hashlib


def create_verification_mod(content=b"test mod content"):
    """Create a manifest entry for a test JAR."""
    return {
        "filename": "example.jar",
        "path": "mods/example.jar",
        "file_size": len(content),
        "hashes": {
            "sha1": hashlib.sha1(content).hexdigest(),
            "sha512": hashlib.sha512(content).hexdigest(),
        },
        "valid": True,
    }


def create_verification_result(mod):
    """Create a minimal Modrinth inspection result."""
    return {
        "mods": [mod],
    }


def test_verify_correct_mod(tmp_path):
    content = b"test mod content"
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    (mods_directory / "example.jar").write_bytes(content)

    result = verify_modrinth_files(
        create_verification_result(create_verification_mod(content)),
        mods_directory
    )

    assert result["checked_count"] == 1
    assert result["verified_count"] == 1
    assert result["missing_files"] == []
    assert result["hash_mismatches"] == []
    assert result["size_mismatches"] == []


def test_detect_missing_mod(tmp_path):
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    result = verify_modrinth_files(
        create_verification_result(create_verification_mod()),
        mods_directory
    )

    assert result["checked_count"] == 0
    assert result["verified_count"] == 0
    assert result["missing_files"] == ["example.jar"]


def test_detect_hash_mismatch(tmp_path):
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    (mods_directory / "example.jar").write_bytes(b"modified content")

    result = verify_modrinth_files(
        create_verification_result(create_verification_mod()),
        mods_directory
    )

    assert result["checked_count"] == 1
    assert result["verified_count"] == 0
    assert len(result["hash_mismatches"]) == 2


def test_detect_size_mismatch(tmp_path):
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    (mods_directory / "example.jar").write_bytes(b"short")

    result = verify_modrinth_files(
        create_verification_result(create_verification_mod()),
        mods_directory
    )

    assert result["verified_count"] == 0
    assert len(result["size_mismatches"]) == 1


def test_verify_unsupported_directory(tmp_path):
    result = verify_modrinth_files(
        create_verification_result(create_verification_mod()),
        tmp_path / "missing"
    )

    assert result["error"] is not None


def test_verify_mod_in_pack_directory(tmp_path):
    content = b"test mod content"
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    (mods_directory / "example.jar").write_bytes(content)

    result = verify_modrinth_files(
        create_verification_result(create_verification_mod(content)),
        tmp_path
    )

    assert result["verified_count"] == 1
