
import hashlib

from analyzer.packwiz import (
    calculate_file_hash,
    inspect_manifest,
    inspect_packwiz,
)


def create_packwiz_pack(tmp_path):
    """Create a small Packwiz project for testing."""
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    manifest_path = mods_directory / "example.pw.toml"

    manifest_path.write_text(
        """
name = "Example Mod"
filename = "example-1.21.1.jar"
side = "both"

[download]
url = "https://example.com/example.jar"
hash-format = "sha256"
hash = "placeholder"
""".strip(),
        encoding="utf-8",
    )

    installed_mod = mods_directory / "example-1.21.1.jar"
    installed_mod.write_bytes(b"example mod data")

    manifest_hash = hashlib.sha256(
        manifest_path.read_bytes()
    ).hexdigest()

    (tmp_path / "pack.toml").write_text(
        """
name = "Test Pack"
version = "1.0.0"
pack-format = "packwiz:1.1.0"

[index]
file = "index.toml"
hash-format = "sha256"
""".strip(),
        encoding="utf-8",
    )

    (tmp_path / "index.toml").write_text(
        f"""
hash-format = "sha256"

[[files]]
file = "mods/example.pw.toml"
hash = "{manifest_hash}"
metafile = true
""".strip(),
        encoding="utf-8",
    )

    return tmp_path


def test_calculate_file_hash(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_bytes(b"hello")

    expected = hashlib.sha256(b"hello").hexdigest()

    assert calculate_file_hash(test_file, "sha256") == expected
    assert calculate_file_hash(test_file, "unknown") is None


def test_inspect_manifest(tmp_path):
    manifest = tmp_path / "example.pw.toml"

    manifest.write_text(
        """
name = "Example Mod"
filename = "example.jar"

[download]
url = "https://example.com/example.jar"
""".strip(),
        encoding="utf-8",
    )

    result = inspect_manifest(manifest)

    assert result["valid"]
    assert result["name"] == "Example Mod"
    assert result["filename"] == "example.jar"


def test_invalid_manifest(tmp_path):
    manifest = tmp_path / "invalid.pw.toml"
    manifest.write_text("this is not valid [toml", encoding="utf-8")

    result = inspect_manifest(manifest)

    assert not result["valid"]
    assert result["error"]


def test_missing_filename(tmp_path):
    manifest = tmp_path / "missing.pw.toml"

    manifest.write_text(
        """
name = "Missing Filename"

[download]
url = "https://example.com/example.jar"
""".strip(),
        encoding="utf-8",
    )

    result = inspect_manifest(manifest)

    assert not result["valid"]
    assert "filename" in result["error"].lower()


def test_inspect_packwiz(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    result = inspect_packwiz(pack)

    assert result["valid"]
    assert result["pack_name"] == "Test Pack"
    assert result["manifest_count"] == 1
    assert result["indexed_file_count"] == 1
    assert result["installed_mod_count"] == 1
    assert result["missing_mods"] == []
    assert result["unindexed_mods"] == []
    assert result["hash_mismatches"] == []


def test_missing_installed_mod(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    (pack / "mods" / "example-1.21.1.jar").unlink()

    result = inspect_packwiz(pack)

    assert result["missing_mods"] == ["example-1.21.1.jar"]


def test_unindexed_installed_mod(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    extra_mod = pack / "mods" / "extra.jar"
    extra_mod.write_bytes(b"extra mod")

    result = inspect_packwiz(pack)

    assert result["unindexed_mods"] == ["extra.jar"]


def test_index_hash_mismatch(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    manifest = pack / "mods" / "example.pw.toml"
    manifest.write_text("name = 'Modified manifest'", encoding="utf-8")

    result = inspect_packwiz(pack)

    assert "mods/example.pw.toml" in result["hash_mismatches"]


def test_non_packwiz_directory(tmp_path):
    result = inspect_packwiz(tmp_path)

    assert result is None


def test_missing_index(tmp_path):
    (tmp_path / "pack.toml").write_text(
        """
name = "Broken Pack"

[index]
file = "index.toml"
""".strip(),
        encoding="utf-8",
    )

    result = inspect_packwiz(tmp_path)

    assert not result["valid"]
    assert "index not found" in result["error"].lower()


def test_invalid_index_entry(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    (pack / "index.toml").write_text(
        """
hash-format = "sha256"

[[files]]
metafile = true
""".strip(),
        encoding="utf-8",
    )

    result = inspect_packwiz(pack)

    assert result["valid"]
    assert len(result["invalid_manifests"]) == 1


def test_missing_indexed_file(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    (pack / "index.toml").write_text(
        """
hash-format = "sha256"

[[files]]
file = "mods/missing.pw.toml"
hash = "abc123"
metafile = true
""".strip(),
        encoding="utf-8",
    )

    result = inspect_packwiz(pack)

    assert "mods/missing.pw.toml" in result["missing_indexed_files"]


def test_unsafe_index_path(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    (pack / "index.toml").write_text(
        """
hash-format = "sha256"

[[files]]
file = "../outside.toml"
metafile = true
""".strip(),
        encoding="utf-8",
    )

    result = inspect_packwiz(pack)

    assert len(result["invalid_manifests"]) == 1
    assert result["invalid_manifests"][0]["error"] == "Unsafe path in index."


def test_invalid_files_section(tmp_path):
    pack = create_packwiz_pack(tmp_path)

    (pack / "index.toml").write_text(
        """
hash-format = "sha256"
files = {}
""".strip(),
        encoding="utf-8",
    )

    result = inspect_packwiz(pack)

    assert not result["valid"]
    assert "invalid files section" in result["error"].lower()
