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

import sys
from pathlib import Path
from unittest import mock

import esptool
import pytest
from intelhex import IntelHexError

from .. import flashing_tool
from ..flashing_tool import (
    ArduinoR3Tool,
    EspTool,
    FlashingError,
    create_tool,
    is_valid_firmware,
)
from ..arduino_r3_flasher import ATMEGA328P, Stk500Error


@pytest.fixture
def firmware(tmp_path: Path) -> str:
    path = tmp_path / "firmware.bin"
    path.write_bytes(b"\x00" * 16)
    return str(path)


def test_create_tool() -> None:
    assert isinstance(create_tool("uno"), ArduinoR3Tool)
    esp_tool = create_tool("esp32c3")
    assert isinstance(esp_tool, EspTool)
    assert esp_tool.chip == "esp32c3"
    assert create_tool("unknown") is None


def test_is_valid_firmware(firmware: str, tmp_path: Path) -> None:
    empty = tmp_path / "empty.bin"
    empty.touch()
    assert is_valid_firmware(firmware)
    assert not is_valid_firmware(str(empty))
    assert not is_valid_firmware(str(tmp_path / "missing.bin"))


def test_arduino_r3_tool_flash(firmware: str) -> None:
    tool = create_tool("uno")
    assert isinstance(tool, ArduinoR3Tool)
    with mock.patch.object(flashing_tool, "flash_hex_file") as flash_mock:
        tool.flash("PORT", firmware)
    flash_mock.assert_called_once_with("PORT", firmware, ATMEGA328P)


@pytest.mark.parametrize(
    "error", [Stk500Error("no answer"), IntelHexError("bad hex"), OSError("no port")]
)
def test_arduino_r3_tool_errors_raise_flashing_error(
    firmware: str, error: Exception
) -> None:
    tool = ArduinoR3Tool(ATMEGA328P)
    with mock.patch.object(flashing_tool, "flash_hex_file", side_effect=error):
        with pytest.raises(FlashingError) as exc_info:
            tool.flash("PORT", firmware)
    assert exc_info.value.__cause__ is error


def test_arduino_r3_tool_bad_port(tmp_path: Path) -> None:
    # Unmocked: the port cannot be opened
    firmware = tmp_path / "firmware.hex"
    firmware.write_text(":0100000000FF\n:00000001FF\n")
    tool = ArduinoR3Tool(ATMEGA328P)
    with pytest.raises(FlashingError, match="nonexistent-ayab-port"):
        tool.flash("/dev/nonexistent-ayab-port", str(firmware))


def test_esptool_flash(firmware: str) -> None:
    with mock.patch("esptool.main") as main_mock:
        EspTool(chip="esp32c3").flash("PORT", firmware)
    main_mock.assert_called_once_with(
        ["--chip", "esp32c3", "--port", "PORT", "write-flash", "0x0", firmware]
    )


def test_esptool_system_exit_raises_flashing_error(firmware: str) -> None:
    # Unmocked: esptool rejects the chip name by raising SystemExit
    tool = EspTool(chip="not-a-chip")
    with pytest.raises(FlashingError) as exc_info:
        tool.flash("PORT", firmware)
    assert isinstance(exc_info.value.__cause__, SystemExit)


def test_esptool_has_streams_in_windowed_app(
    firmware: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The standard streams are None in the packaged (windowed) app
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)

    def use_streams(args: list[str]) -> None:
        # Fails if a stream is None, which `flash` turns into a FlashingError
        for stream in (sys.stdout, sys.stderr):
            stream.write("output")
            stream.flush()

    with mock.patch("esptool.main", side_effect=use_streams) as main_mock:
        EspTool(chip="esp32c3").flash("PORT", firmware)
    main_mock.assert_called_once()


def test_esptool_bad_port_raises_flashing_error(firmware: str) -> None:
    # Unmocked: esptool cannot open the port
    tool = EspTool(chip="esp32c3")
    with pytest.raises(FlashingError) as exc_info:
        tool.flash("/dev/nonexistent-ayab-port", firmware)
    # Raised when opening the port, not earlier (e.g. by stream handling)
    assert isinstance(exc_info.value.__cause__, esptool.util.FatalError)
    assert "/dev/nonexistent-ayab-port" in str(exc_info.value.__cause__)
