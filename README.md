# Modpack Analyzer

Modpack Analyzer is a Python command-line application for inspecting and validating Minecraft modpacks. It helps identify duplicate mods, inspect mod metadata, check Minecraft version and mod-loader compatibility, validate Packwiz projects, and inspect Modrinth modpack archives.

It can also verify downloaded mod files against the hashes and file sizes recorded in a Modrinth `.mrpack` manifest.
## Author

Umer Khan

## Features

### Mod directory analysis
- Scans Minecraft mods directories for JAR files.
- Extracts mod metadata from Fabric, Forge, and NeoForge metadata formats, including supported legacy metadata.
- Calculates SHA-256 hashes.
- Detects duplicate mod files.

### Compatibility analysis
- Checks mod compatibility against a specified Minecraft version.
- Checks compatibility with Fabric, Forge, NeoForge, or Quilt.
- Reports compatibility information based on the metadata available in each mod.

### Packwiz validation
- Inspects Packwiz projects and their manifests.
- Validates project and index information.
- Checks file hashes.
- Detects missing indexed files and unindexed mod files.
- Identifies invalid manifests, unsupported hashes, and unsafe paths.
- Compares expected mod files with installed files.

### Modrinth archive inspection
- Opens and validates `.mrpack` archives.
- Inspects Minecraft and mod-loader dependencies.
- Validates file paths, download URLs, hashes, and file sizes.
- Detects duplicate archive paths and invalid manifest entries.
- Reports override information.

### Downloaded mod verification
- Verifies downloaded files against a Modrinth `.mrpack` manifest.
- Supports SHA-1 and SHA-512 hash verification.
- Checks expected file sizes.
- Reports missing files, size mismatches, and hash mismatches.

## Requirements

- Python 3.11 or newer.
- pip.
- pytest (for running the test suite).

The application uses Python's standard library for its core functionality.

## Installation

Clone or download this repository and navigate to its directory.

Install the testing dependency:

```bash
pip install -r requirements.txt
```

## Usage

Run the application from the project directory:

```bash
python project.py [path] [options]
```

### View available options

```bash
python project.py --help
```

### Analyze a mods directory

```bash
python project.py ./mods
```

### Analyze a Prism Launcher instance

Provide the path to the instance directory:

```bash
python project.py "/path/to/PrismInstance"
```

### Check Minecraft and mod-loader compatibility

Specify the Minecraft version and loader:

```bash
python project.py ./mods --minecraft 1.21.1 --loader neoforge
```

Supported loaders:

- Fabric
- Forge
- NeoForge
- Quilt

### Inspect a Packwiz project

Provide the path to the Packwiz project directory:

```bash
python project.py "/path/to/PackwizProject"
```

### Inspect a Modrinth modpack

Provide the path to a `.mrpack` archive:

```bash
python project.py example.mrpack
```

### Verify downloaded mods

Use `--verify-dir` to compare downloaded files against the manifest in a `.mrpack` archive:

```bash
python project.py example.mrpack --verify-dir ./downloaded-mods
```

The verification report includes:

- Number of files checked.
- Number of files successfully verified.
- Missing files.
- File size mismatches.
- Hash mismatches.
- Invalid manifest entries skipped.

The command returns a nonzero exit status if verification fails.

## Running Tests

The project uses pytest.

Run the complete test suite:

```bash
pytest -v
```

Or use the shorter output:

```bash
pytest -q
```

The tests cover metadata extraction, compatibility analysis, Packwiz validation, Modrinth archive inspection, downloaded-file verification, and command-line functionality.

## Project Structure

```text
modpack-analyzer/
│
├── analyzer/
│   ├── __init__.py
│   ├── compatibility.py
│   ├── metadata.py
│   ├── modrinth.py
│   ├── packwiz.py
│   ├── test_compatibility.py
│   ├── test_metadata.py
│   ├── test_modrinth.py
│   └── test_packwiz.py
│
├── project.py
├── test_project.py
├── requirements.txt
└── README.md
```

## Design

The application is organized into separate modules so that each major responsibility can be maintained and tested independently.

- `metadata.py` handles mod metadata extraction.
- `compatibility.py` handles Minecraft version and loader compatibility checks.
- `packwiz.py` handles Packwiz project validation.
- `modrinth.py` handles Modrinth archive inspection and downloaded-file verification.
- `project.py` provides the command-line interface.

## License

No license has been specified yet.
