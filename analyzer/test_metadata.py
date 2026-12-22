import json
import zipfile

from analyzer.metadata import extract_metadata


def create_jar(path, filename, content):
    """Create a sample JAR containing a metadata file."""
    with zipfile.ZipFile(path, "w") as jar:
        jar.writestr(filename, content)


def test_neoforge_minecraft_dependency(tmp_path):
    jar_path = tmp_path / "dependencies.jar"

    metadata = """
[[mods]]
modId = "examplemod"
version = "1.0.0"
displayName = "Example Mod"

[[dependencies.examplemod]]
modId = "neoforge"
type = "required"
versionRange = "[21.1.219,)"

[[dependencies.examplemod]]
modId = "minecraft"
type = "required"
versionRange = "[1.21.1,1.22)"
"""

    create_jar(
        jar_path,
        "META-INF/neoforge.mods.toml",
        metadata
    )

    result = extract_metadata(jar_path)

    assert result["version"] == "1.0.0"
    assert result["minecraft_version"] == "[1.21.1,1.22)"


def test_version_placeholder(tmp_path):
    jar_path = tmp_path / "placeholder.jar"

    metadata = """
[[mods]]
modId = "examplemod"
version = "${file.jarVersion}"
displayName = "Example Mod"
"""

    create_jar(
        jar_path,
        "META-INF/neoforge.mods.toml",
        metadata
    )

    result = extract_metadata(jar_path)

    assert result["version"] is None
    assert result["version_placeholder"] == "${file.jarVersion}"



def test_multiple_dependency_groups(tmp_path):
    jar_path = tmp_path / "multiple-dependencies.jar"

    metadata = """
[[mods]]
modId = "examplemod"
version = "1.0.0"
displayName = "Example Mod"

[[dependencies.examplemod]]
modId = "neoforge"
versionRange = "[21.1.219,)"

[[dependencies.examplemod]]
modId = "minecraft"
versionRange = "[1.21.1,1.22)"

[[dependencies.anothermod]]
modId = "minecraft"
versionRange = "[1.20.1]"
"""

    create_jar(
        jar_path,
        "META-INF/neoforge.mods.toml",
        metadata
    )

    result = extract_metadata(jar_path)

    assert result["minecraft_version"] == "[1.21.1,1.22)"
