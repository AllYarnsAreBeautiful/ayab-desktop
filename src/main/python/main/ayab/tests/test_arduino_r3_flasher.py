# -*- coding: utf-8 -*-
# This file is part of AYAB.
#
#    AYAB is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    AYAB is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with AYAB.  If not, see <http://www.gnu.org/licenses/>.
#
#    Copyright 2014 Sebastian Oliva, Christian Obersteiner,
#       Andreas Müller, Christian Gerbrandt
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop

from pathlib import Path
from unittest import mock

import pytest

from ..arduino_r3_flasher import (
    ATMEGA328P,
    AvrDevice,
    Stk500Error,
    Stk500v1,
    flash_hex_file,
    flash_image,
)


class FakeOptiboot:
    """Serial port with an ATmega328P running Optiboot behind it."""

    def __init__(self, signature: bytes = ATMEGA328P.signature, sync_after: int = 0):
        self.flash = bytearray(b"\xff" * (32 * 1024))
        self.signature = signature
        # Number of GET_SYNC commands ignored, as while the board resets
        self.sync_after = sync_after
        self.dtr = self.rts = True
        self.resets = 0
        self.written: list[int] = []
        self.left = False
        self._address = 0
        self._output = bytearray()

    def reset_input_buffer(self) -> None:
        self._output.clear()

    def read(self, size: int = 1) -> bytes:
        data = bytes(self._output[:size])
        del self._output[:size]
        return data

    def write(self, data: bytes) -> int:
        assert data[-1] == 0x20  # CRC_EOP
        command, args = data[0], data[1:-1]
        response = b""
        if command == 0x30:  # GET_SYNC
            if self.sync_after > 0:
                self.sync_after -= 1
                return len(data)
        elif command == 0x75:
            response = self.signature
        elif command == 0x55:
            self._address = int.from_bytes(args[:2], "little") * 2
        elif command == 0x64:
            size = int.from_bytes(args[:2], "big")
            assert args[2] == ord("F")
            assert len(args) == 3 + size
            assert self._address % ATMEGA328P.page_size == 0
            self.flash[self._address : self._address + size] = args[3:]
            self.written.append(self._address)
        elif command == 0x74:
            size = int.from_bytes(args[:2], "big")
            response = bytes(self.flash[self._address : self._address + size])
        elif command == 0x51:
            self.left = True
        self._output += b"\x14" + response + b"\x10"
        return len(data)


def no_sleep(seconds: float) -> None:
    pass


def test_flash_image_writes_and_verifies() -> None:
    board = FakeOptiboot(sync_after=3)
    image = bytes(range(256)) * 2 + b"\xff" * 128 + b"\x42"
    flash_image(Stk500v1(board, no_sleep), ATMEGA328P, image)
    assert board.flash[: len(image)] == image
    # The empty page at 0x200 is skipped
    assert board.written == [0x000, 0x080, 0x100, 0x180, 0x280]
    assert board.left


def test_flash_image_wrong_signature() -> None:
    board = FakeOptiboot(signature=b"\x1e\x95\x14")
    programmer = Stk500v1(board, no_sleep)
    with pytest.raises(Stk500Error, match="signature"):
        flash_image(programmer, ATMEGA328P, b"\x00")
    assert board.written == []


def test_flash_image_too_large() -> None:
    board = FakeOptiboot()
    programmer = Stk500v1(board, no_sleep)
    image = b"\x00" * 32 * 1024
    with pytest.raises(Stk500Error, match="too large"):
        flash_image(programmer, ATMEGA328P, image)
    assert board.written == []


@pytest.mark.parametrize("image", [b"", b"\xff" * 300])
def test_flash_image_empty(image: bytes) -> None:
    board = FakeOptiboot()
    with pytest.raises(Stk500Error, match="no data"):
        flash_image(Stk500v1(board, no_sleep), ATMEGA328P, image)
    assert board.written == []
    assert not board.left


def test_flash_image_no_bootloader() -> None:
    programmer = Stk500v1(FakeOptiboot(sync_after=100), no_sleep)
    with pytest.raises(Stk500Error, match="does not answer"):
        flash_image(programmer, ATMEGA328P, b"\x00")


def test_flash_image_verification_failure() -> None:
    class FaultyFlash(FakeOptiboot):
        def write(self, data: bytes) -> int:
            if data[0] == 0x64:  # PROG_PAGE: one bit stuck
                data = data[:4] + bytes([data[4] & 0xFE]) + data[5:]
            return super().write(data)

    device = AvrDevice("test", ATMEGA328P.signature, 1024, 128)
    programmer = Stk500v1(FaultyFlash(), no_sleep)
    with pytest.raises(Stk500Error, match="Verification failed at address 0x0000"):
        flash_image(programmer, device, b"\x01")


def test_reset_toggles_dtr_and_rts() -> None:
    states: list[tuple[bool, bool]] = []
    board = FakeOptiboot()

    def sleep(seconds: float) -> None:
        states.append((board.dtr, board.rts))

    Stk500v1(board, sleep).reset()
    assert states == [(False, False), (True, True)]


def test_flash_hex_file(tmp_path: Path) -> None:
    firmware = tmp_path / "firmware.hex"
    # 2 bytes at 0x0000, 1 byte at 0x0004
    firmware.write_text(":020000000102FB\n:0100040003F8\n:00000001FF\n")
    board = FakeOptiboot()
    with mock.patch("serial.Serial") as serial_mock:
        serial_mock.return_value.__enter__.return_value = board
        flash_hex_file("PORT", str(firmware), ATMEGA328P)
    serial_mock.assert_called_once_with("PORT", 115200, timeout=1, write_timeout=1)
    assert board.flash[:6] == b"\x01\x02\xff\xff\x03\xff"
    assert board.written == [0x000]


def test_flash_hex_file_bad_port(tmp_path: Path) -> None:
    firmware = tmp_path / "firmware.hex"
    firmware.write_text(":0100000000FF\n:00000001FF\n")
    with pytest.raises(OSError):
        flash_hex_file("/dev/nonexistent-ayab-port", str(firmware), ATMEGA328P)


def test_flash_hex_file_beyond_flash(tmp_path: Path) -> None:
    firmware = tmp_path / "firmware.hex"
    # 1 byte at 0x100000 (extended linear address 0x0010): never expanded
    firmware.write_text(":020000040010EA\n:0100000000FF\n:00000001FF\n")
    with mock.patch("serial.Serial") as serial_mock:
        with pytest.raises(Stk500Error, match="too large.*0x100000"):
            flash_hex_file("PORT", str(firmware), ATMEGA328P)
    serial_mock.assert_not_called()
