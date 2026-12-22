
import pytest
import hashlib
import json
import zipfile

from project import (
    find_mods_directory,
    scan_mods,
    calculate_sha256,
    find_duplicate_files,
    main,
)


def test_find_mods_directory(tmp_path):
    mods = tmp_path / "mods"
    mods.mkdir()

    assert find_mods_directory(tmp_path) == mods
    assert find_mods_directory(mods) == mods


def test_find_mods_directory_with_direct_jars(tmp_path):
    jar = tmp_path / "example.jar"
    jar.write_bytes(b"example")

    assert find_mods_directory(tmp_path) == tmp_path


def test_find_mods_directory_invalid(tmp_path):
    with pytest.raises(FileNotFoundError):
        find_mods_directory(tmp_path / "missing")


def test_scan_mods(tmp_path):
    (tmp_path / "mod_a.jar").write_bytes(b"a")
    (tmp_path / "mod_b.jar").write_bytes(b"b")
    (tmp_path / "config.json").write_text("{}")
    (tmp_path / "readme.txt").write_text("test")

    mods = scan_mods(tmp_path)

    assert len(mods) == 2
    assert [mod.name for mod in mods] == [
        "mod_a.jar",
        "mod_b.jar"
    ]


def test_scan_mods_case_insensitive_extension(tmp_path):
    mod_file = tmp_path / "mod.JAR"
    mod_file.write_bytes(b"a")

    mods = scan_mods(tmp_path)

    assert len(mods) == 1
    assert mods[0].suffix.lower() == ".jar"


def test_calculate_sha256(tmp_path):
    file = tmp_path / "example.jar"
    file.write_bytes(b"hello world")

    expected = hashlib.sha256(b"hello world").hexdigest()

    assert calculate_sha256(file) == expected


def test_find_duplicate_files(tmp_path):
    file_a = tmp_path / "mod_a.jar"
    file_b = tmp_path / "mod_b.jar"
    file_c = tmp_path / "mod_c.jar"

    file_a.write_bytes(b"identical content")
    file_b.write_bytes(b"identical content")
    file_c.write_bytes(b"different content")

    duplicates = find_duplicate_files([
        file_a,
        file_b,
        file_c
    ])

    assert len(duplicates) == 1

    duplicate_paths = list(duplicates.values())[0]

    assert file_a in duplicate_paths
    assert file_b in duplicate_paths
    assert file_c not in duplicate_paths


def test_no_duplicates(tmp_path):
    file_a = tmp_path / "mod_a.jar"
    file_b = tmp_path / "mod_b.jar"

    file_a.write_bytes(b"first")
    file_b.write_bytes(b"second")

    assert find_duplicate_files([file_a, file_b]) == {}


def create_test_mrpack(tmp_path):
    """Create a valid minimal Modrinth archive."""
    pack_path = tmp_path / "test.mrpack"

    manifest = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0.0",
        "name": "CLI Test Pack",
        "files": [],
        "dependencies": {
            "minecraft": "1.21.1",
            "neoforge": "21.1.268",
        },
    }

    with zipfile.ZipFile(pack_path, "w") as archive:
        archive.writestr(
            "modrinth.index.json",
            json.dumps(manifest)
        )

    return pack_path


def create_test_mrpack_with_mod(tmp_path, content=b"test mod content"):
    """Create a Modrinth archive containing one mod entry."""
    pack_path = tmp_path / "test-with-mod.mrpack"

    manifest = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0.0",
        "name": "CLI Verification Test Pack",
        "files": [
            {
                "path": "mods/example.jar",
                "hashes": {
                    "sha1": hashlib.sha1(content).hexdigest(),
                    "sha512": hashlib.sha512(content).hexdigest(),
                },
                "downloads": [
                    "https://example.com/example.jar"
                ],
                "fileSize": len(content),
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

    with zipfile.ZipFile(pack_path, "w") as archive:
        archive.writestr(
            "modrinth.index.json",
            json.dumps(manifest)
        )

    return pack_path


def test_main_with_valid_mrpack(tmp_path, monkeypatch, capsys):
    pack_path = create_test_mrpack(tmp_path)

    monkeypatch.setattr(
        "sys.argv",
        ["project.py", str(pack_path)]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Format: Modrinth .mrpack" in output
    assert "CLI Test Pack" in output
    assert "Minecraft version: 1.21.1" in output
    assert "Loader: neoforge" in output
    assert "Manifest status: VALID" in output


def test_main_with_invalid_mrpack(tmp_path, monkeypatch, capsys):
    pack_path = tmp_path / "invalid.mrpack"
    pack_path.write_text("This is not a ZIP archive.")

    monkeypatch.setattr(
        "sys.argv",
        ["project.py", str(pack_path)]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Format: Modrinth .mrpack" in output
    assert "Error: File is not a zip file" in output
    assert "Manifest status: INVALID" not in output


def test_main_with_successful_verification(tmp_path, monkeypatch, capsys):
    content = b"correct mod content"
    pack_path = create_test_mrpack_with_mod(tmp_path, content)

    mods_directory = tmp_path / "downloaded-mods"
    mods_directory.mkdir()
    (mods_directory / "example.jar").write_bytes(content)

    monkeypatch.setattr(
        "sys.argv",
        [
            "project.py",
            str(pack_path),
            "--verify-dir",
            str(mods_directory),
        ]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Files checked: 1" in output
    assert "Files verified: 1" in output
    assert "File verification status: PASSED" in output


def test_main_with_missing_downloaded_mod(tmp_path, monkeypatch, capsys):
    pack_path = create_test_mrpack_with_mod(tmp_path)

    mods_directory = tmp_path / "downloaded-mods"
    mods_directory.mkdir()

    monkeypatch.setattr(
        "sys.argv",
        [
            "project.py",
            str(pack_path),
            "--verify-dir",
            str(mods_directory),
        ]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Missing files: 1" in output
    assert "example.jar" in output
    assert "File verification status: FAILED" in output


def test_main_with_modified_downloaded_mod(tmp_path, monkeypatch, capsys):
    content = b"correct mod content"
    modified_content = b"wrong mod content!!"

    assert len(content) == len(modified_content)

    pack_path = create_test_mrpack_with_mod(tmp_path, content)

    mods_directory = tmp_path / "downloaded-mods"
    mods_directory.mkdir()
    (mods_directory / "example.jar").write_bytes(modified_content)

    monkeypatch.setattr(
        "sys.argv",
        [
            "project.py",
            str(pack_path),
            "--verify-dir",
            str(mods_directory),
        ]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Hash mismatches: 2" in output
    assert "Size mismatches: 0" in output
    assert "File verification status: FAILED" in output


def test_main_with_invalid_verification_directory(
    tmp_path, monkeypatch, capsys
):
    pack_path = create_test_mrpack_with_mod(tmp_path)

    missing_directory = tmp_path / "does-not-exist"

    monkeypatch.setattr(
        "sys.argv",
        [
            "project.py",
            str(pack_path),
            "--verify-dir",
            str(missing_directory),
        ]
    )

    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "Verification error:" in output
    assert "Verification directory does not exist" in output


def test_verify_dir_rejected_for_non_mrpack(tmp_path, monkeypatch):
    mods_directory = tmp_path / "mods"
    mods_directory.mkdir()

    monkeypatch.setattr(
        "sys.argv",
        [
            "project.py",
            str(mods_directory),
            "--verify-dir",
            str(mods_directory),
        ]
    )

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2
