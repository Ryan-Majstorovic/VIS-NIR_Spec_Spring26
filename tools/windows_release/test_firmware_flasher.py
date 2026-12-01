import hashlib
import json
import msvcrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import firmware_flasher as flasher


class FirmwareFlashTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.backups = self.directory / "backups"
        self.image = b"production firmware bytes"
        (self.directory / flasher.IMAGE_NAME).write_bytes(self.image)
        (self.directory / "manifest.json").write_text(json.dumps({
            "firmware": "production", "bin_sha256": hashlib.sha256(self.image).hexdigest(),
        }), encoding="utf-8")
        self.calls = []
        self.backup_size = flasher.FLASH_SIZE
        self.readback = self.image
        self.device_id = "0x431"
        self.flash_size_reported = 512

    def programmer(self, _cli, *args, report):
        self.calls.append(args)
        if "-u" in args:
            size = int(args[-2], 16)
            args[-1].write_bytes(bytes(self.backup_size) if size == flasher.FLASH_SIZE else self.readback)
        elif "-d" in args:
            image_path = args[args.index("-d") + 1]
            self.assertEqual(image_path.read_bytes(), self.image)
            self.assertEqual(args[-2:], (flasher.FLASH_BASE, "-v"))
            self.assertTrue(list(self.backups.glob("*/before-update.bin")))
        return f"Device ID   : {self.device_id}\nFlash size  : {self.flash_size_reported} KBytes\n"

    def flash(self):
        with patch.object(flasher, "run_programmer", side_effect=self.programmer):
            return flasher.flash_firmware(
                Path("STM32_Programmer_CLI.exe"), "ABCD1234", self.directory, self.backups, lambda _: None,
            )

    def test_programs_only_after_backup_and_resets_only_after_readback(self):
        backup = self.flash()
        self.assertEqual(backup.stat().st_size, flasher.FLASH_SIZE)
        self.assertTrue(backup.with_suffix(".json").is_file())
        self.assertTrue(all("sn=ABCD1234" in call for call in self.calls))
        self.assertIn("-u", self.calls[1])
        self.assertIn("-d", self.calls[2])
        self.assertIn("-u", self.calls[3])
        self.assertIn("-rst", self.calls[4])

    def test_bad_checksum_stops_before_connecting(self):
        (self.directory / flasher.IMAGE_NAME).write_bytes(b"tampered image")
        with self.assertRaisesRegex(RuntimeError, "checksum does not match"):
            self.flash()
        self.assertEqual(self.calls, [])

    def test_wrong_device_stops_before_backup_or_programming(self):
        self.device_id = "0x413"
        with self.assertRaisesRegex(RuntimeError, "STM32F411"):
            self.flash()
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(list(self.backups.glob("*/before-update.bin")))

    def test_wrong_flash_size_stops_before_backup_or_programming(self):
        self.flash_size_reported = 256
        with self.assertRaisesRegex(RuntimeError, "expected 512 KiB"):
            self.flash()
        self.assertEqual(len(self.calls), 1)

    def test_second_update_cannot_connect_while_the_first_holds_the_lock(self):
        self.backups.mkdir()
        with (self.backups / ".update.lock").open("a+b") as lock:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            with self.assertRaisesRegex(RuntimeError, "already in progress"):
                self.flash()
        self.assertEqual(self.calls, [])

    def test_incomplete_backup_stops_before_programming(self):
        self.backup_size = 1024
        with self.assertRaisesRegex(RuntimeError, "backup is incomplete"):
            self.flash()
        self.assertTrue(all("-d" not in call for call in self.calls))
        self.assertFalse(list(self.backups.glob("*/before-update.bin")))

    def test_incorrect_readback_preserves_the_backup_and_skips_reset(self):
        self.readback = b"invalid"
        with self.assertRaisesRegex(RuntimeError, "Flash verification failed"):
            self.flash()
        self.assertTrue(list(self.backups.glob("*/before-update.bin")))
        self.assertTrue(all("-rst" not in call for call in self.calls))

    def test_lists_distinct_probes_without_selecting_a_target(self):
        output = "ST-LINK SN   : ABCDEF12\nST-LINK SN   : 00112233\nST-LINK SN : ABCDEF12\n"
        with patch.object(flasher, "run_programmer", return_value=output) as programmer:
            probes = flasher.list_probes(Path("cli.exe"), report=lambda _: None)
        self.assertEqual(probes, ("ABCDEF12", "00112233"))
        self.assertEqual(programmer.call_args.args[1:], ("-l", "st-link-only"))


if __name__ == "__main__":
    unittest.main()
