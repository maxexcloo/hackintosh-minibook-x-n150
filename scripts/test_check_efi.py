import plistlib
import tempfile
import unittest
from pathlib import Path

from check_efi import check


class CheckEfiTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.oc = Path(directory.name)
        for path in (
            "ACPI/A.aml",
            "Drivers/D.efi",
            "Kexts/K.kext/Contents/Info.plist",
            "Kexts/K.kext/Contents/MacOS/K",
        ):
            self.touch(path)
        self.kext = {
            "BundlePath": "K.kext",
            "ExecutablePath": "Contents/MacOS/K",
            "PlistPath": "Contents/Info.plist",
        }
        self.config = {
            "ACPI": {"Add": [{"Path": "A.aml"}]},
            "Kernel": {"Add": [self.kext]},
            "PlatformInfo": {
                "Generic": {
                    "MLB": "",
                    "ROM": b"",
                    "SystemSerialNumber": "",
                    "SystemUUID": "",
                }
            },
            "UEFI": {"Drivers": [{"Path": "D.efi"}]},
        }

    def touch(self, path):
        (self.oc / path).parent.mkdir(parents=True, exist_ok=True)
        (self.oc / path).touch()

    def check(self):
        (self.oc / "config.plist").write_bytes(plistlib.dumps(self.config))
        return check(self.oc)

    def test_matching(self):
        self.assertEqual(self.check(), [])

    def test_codeless_kext(self):
        self.kext["ExecutablePath"] = ""
        self.assertEqual(self.check(), [])

    def test_entries_missing_from_disk(self):
        self.config["ACPI"]["Add"].append({"Path": "B.aml"})
        self.config["Kernel"]["Add"].append({**self.kext, "BundlePath": "B.kext"})
        self.config["UEFI"]["Drivers"].append({"Path": "B.efi"})
        self.assertEqual(
            self.check(),
            [
                "ACPI/Add: B.aml is not on disk",
                "UEFI/Drivers: B.efi is not on disk",
                "Kernel/Add: B.kext is not on disk",
            ],
        )

    def test_files_missing_from_config(self):
        self.touch("ACPI/B.aml")
        self.touch("Drivers/B.efi")
        self.touch("Kexts/K.kext/Contents/PlugIns/B.kext/Contents/Info.plist")
        self.assertEqual(
            self.check(),
            [
                "ACPI/Add: B.aml is not in config.plist",
                "UEFI/Drivers: B.efi is not in config.plist",
                "Kernel/Add: K.kext/Contents/PlugIns/B.kext is not in config.plist",
            ],
        )

    def test_wrong_kext_paths(self):
        self.kext.update(ExecutablePath="Contents/MacOS/X", PlistPath="X.plist")
        self.assertEqual(
            self.check(),
            [
                "Kernel/Add: K.kext/Contents/MacOS/X is not on disk",
                "Kernel/Add: K.kext/X.plist is not on disk",
            ],
        )

    def test_platform_info_does_not_print_value(self):
        self.config["PlatformInfo"]["Generic"]["MLB"] = "value"
        self.assertEqual(self.check(), ["PlatformInfo > Generic: MLB must stay blank"])

    def test_invalid_plist(self):
        for content in (b"<plist><dict>", b"not a plist"):
            (self.oc / "config.plist").write_bytes(content)
            self.assertIn("invalid plist", check(self.oc)[0])


if __name__ == "__main__":
    unittest.main()
