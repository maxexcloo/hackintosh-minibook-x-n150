"""Check that EFI/OC/config.plist is valid and agrees with the files on disk."""

import plistlib
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError


def compare(section, listed, on_disk):
    """Report entries missing from disk and files missing from the config."""
    return [
        f"{section}: {path} is not on disk" for path in sorted(listed - on_disk)
    ] + [
        f"{section}: {path} is not in config.plist" for path in sorted(on_disk - listed)
    ]


def find(directory, pattern):
    return {path.relative_to(directory).as_posix() for path in directory.rglob(pattern)}


def check(oc):
    """Return a list of problems found in an OpenCore folder."""
    try:
        config = plistlib.loads((oc / "config.plist").read_bytes())
    except (ExpatError, ValueError) as error:
        return [f"config.plist: invalid plist: {error}"]

    errors = [
        f"PlatformInfo > Generic: {key} must stay blank"
        for key in ("MLB", "ROM", "SystemSerialNumber", "SystemUUID")
        if config["PlatformInfo"]["Generic"][key]
    ]

    acpi = {entry["Path"] for entry in config["ACPI"]["Add"]}
    drivers = {entry["Path"] for entry in config["UEFI"]["Drivers"]}
    kexts = {entry["BundlePath"] for entry in config["Kernel"]["Add"]}
    errors += compare("ACPI/Add", acpi, find(oc / "ACPI", "*.aml"))
    errors += compare("UEFI/Drivers", drivers, find(oc / "Drivers", "*.efi"))
    errors += compare("Kernel/Add", kexts, find(oc / "Kexts", "*.kext"))

    for entry in config["Kernel"]["Add"]:
        bundle = entry["BundlePath"]
        if not (oc / "Kexts" / bundle).is_dir():
            continue
        # Codeless kexts have a blank ExecutablePath.
        if (
            entry["ExecutablePath"]
            and not (oc / "Kexts" / bundle / entry["ExecutablePath"]).is_file()
        ):
            errors.append(
                f"Kernel/Add: {bundle}/{entry['ExecutablePath']} is not on disk"
            )
        if not (oc / "Kexts" / bundle / entry["PlistPath"]).is_file():
            errors.append(f"Kernel/Add: {bundle}/{entry['PlistPath']} is not on disk")

    return errors


if __name__ == "__main__":
    problems = check(Path(sys.argv[1] if len(sys.argv) > 1 else "EFI/OC"))
    for problem in problems:
        print(problem, file=sys.stderr)
    sys.exit(bool(problems))
