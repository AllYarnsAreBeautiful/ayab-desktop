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
import time
from pathlib import Path
from unittest import mock

import pytest
import serial

from ..flashing_tool import (
    AvrDudeTool,
    BossacTool,
    EspTool,
    ExecutableFlashingTool,
    FlashingError,
    create_tool,
    is_valid_firmware,
)


class FakeAppContext:
    def get_resource(self, path: str) -> str:
        return "/res/" + path


@pytest.fixture
def firmware(tmp_path: Path) -> str:
    path = tmp_path / "firmware.bin"
    path.write_bytes(b"\x00" * 16)
    return str(path)


def test_create_tool() -> None:
    assert isinstance(create_tool("uno"), AvrDudeTool)
    assert isinstance(create_tool("r4_wifi"), BossacTool)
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


@pytest.mark.parametrize(
    "os_name,binary",
    [("Windows", "avrdude.exe"), ("Darwin", "avrdude_mac")],
)
def test_avrdude_bundled_command(os_name: str, binary: str, firmware: str) -> None:
    tool = AvrDudeTool(device="atmega328p", programmer="arduino")
    cmd = tool.generate_command(os_name, "PORT", firmware, FakeAppContext())
    assert cmd == [
        f"/res/ayab/firmware/{binary}",
        *("-p", "atmega328p", "-c", "arduino", "-P", "PORT", "-b115200", "-D"),
        f"-Uflash:w:{firmware}:i",
        *("-C", "/res/ayab/firmware/avrdude.conf"),
    ]


def test_avrdude_linux_bundled(firmware: str) -> None:
    tool = AvrDudeTool(device="atmega328p", programmer="arduino")
    with mock.patch("platform.machine", return_value="x86_64"):
        cmd = tool.generate_command("Linux", "PORT", firmware, FakeAppContext())
    assert cmd is not None
    assert cmd[0] == "/res/ayab/firmware/avrdude_linux"
    assert cmd[-2:] == ["-C", "/res/ayab/firmware/avrdude.conf"]


def test_avrdude_linux_other_arch_uses_path(firmware: str) -> None:
    tool = AvrDudeTool(device="atmega328p", programmer="arduino")
    with (
        mock.patch("platform.machine", return_value="aarch64"),
        mock.patch("shutil.which", return_value="/usr/bin/avrdude"),
    ):
        cmd = tool.generate_command("Linux", "PORT", firmware, FakeAppContext())
    assert cmd is not None
    assert cmd[0] == "/usr/bin/avrdude"
    assert "-C" not in cmd


def test_avrdude_linux_other_arch_missing(firmware: str) -> None:
    tool = AvrDudeTool(device="atmega328p", programmer="arduino")
    app_context = FakeAppContext()
    with (
        mock.patch("platform.machine", return_value="aarch64"),
        mock.patch("shutil.which", return_value=None),
    ):
        with pytest.raises(FlashingError):
            tool.flash("Linux", "PORT", firmware, app_context)


@pytest.mark.parametrize(
    "os_name,binary",
    [("Windows", "bossac.exe"), ("Darwin", "bossac_mac")],
)
def test_bossac_bundled_command(os_name: str, binary: str, firmware: str) -> None:
    cmd = BossacTool().generate_command(os_name, "PORT", firmware, FakeAppContext())
    assert cmd == [
        f"/res/ayab/firmware/{binary}",
        *("--port=PORT", "-U", "-e", "-w", firmware, "-R"),
    ]


def test_bossac_linux(firmware: str) -> None:
    with mock.patch("platform.machine", return_value="x86_64"):
        cmd = BossacTool().generate_command("Linux", "P", firmware, FakeAppContext())
    assert cmd is not None
    assert cmd[0] == "/res/ayab/firmware/bossac_linux"
    with (
        mock.patch("platform.machine", return_value="aarch64"),
        mock.patch("shutil.which", return_value="/usr/bin/bossac"),
    ):
        cmd = BossacTool().generate_command("Linux", "P", firmware, FakeAppContext())
    assert cmd is not None
    assert cmd[0] == "/usr/bin/bossac"


def test_bossac_flash_touches_then_runs(firmware: str) -> None:
    tool = BossacTool(bootloader_delay=0)
    calls: list[str] = []
    with (
        mock.patch("serial.Serial") as serial_mock,
        mock.patch.object(tool, "_run", side_effect=lambda c: calls.append(c[0])),
    ):
        serial_mock.return_value.__enter__.side_effect = (
            lambda: calls.append("touch") or serial_mock.return_value
        )
        tool.flash("Darwin", "PORT", firmware, FakeAppContext())
    serial_mock.assert_called_once_with("PORT", 1200)
    assert calls == ["touch", "/res/ayab/firmware/bossac_mac"]


def test_bossac_bad_port_raises_flashing_error(firmware: str) -> None:
    tool = BossacTool(bootloader_delay=0)
    app_context = FakeAppContext()
    error = serial.SerialException("cannot open port")
    with (
        mock.patch("serial.Serial", side_effect=error),
        mock.patch.object(tool, "_run") as run_mock,
    ):
        with pytest.raises(FlashingError) as exc_info:
            tool.flash("Darwin", "PORT", firmware, app_context)
    assert exc_info.value.__cause__ is error
    run_mock.assert_not_called()


def test_bossac_disconnect_during_touch_raises_flashing_error(firmware: str) -> None:
    tool = BossacTool(bootloader_delay=0)
    app_context = FakeAppContext()
    # pyserial does not convert the OSError raised when setting DTR
    error = OSError("disconnected")
    with (
        mock.patch("serial.Serial") as serial_mock,
        mock.patch.object(tool, "_run") as run_mock,
    ):
        context = serial_mock.return_value
        context.__exit__.return_value = False  # do not swallow the error
        port = context.__enter__.return_value
        type(port).dtr = mock.PropertyMock(side_effect=error)
        with pytest.raises(FlashingError) as exc_info:
            tool.flash("Darwin", "PORT", firmware, app_context)
    assert exc_info.value.__cause__ is error
    run_mock.assert_not_called()


@pytest.mark.parametrize(
    "controller,missing",
    [("uno", "avrdude_mac"), ("uno", "avrdude.conf"), ("r4_wifi", "bossac_mac")],
)
def test_missing_resource_raises_flashing_error(
    controller: str, missing: str, firmware: str
) -> None:
    def get_resource(path: str) -> str:
        # Like fbs
        if path.endswith(missing):
            raise FileNotFoundError(path)
        return path

    tool = create_tool(controller)
    assert isinstance(tool, ExecutableFlashingTool)
    app_context = mock.Mock(get_resource=get_resource)
    with (
        mock.patch.object(tool, "prepare") as prepare_mock,
        mock.patch.object(tool, "_run") as run_mock,
    ):
        with pytest.raises(FlashingError) as exc_info:
            tool.flash("Darwin", "PORT", firmware, app_context)
    assert isinstance(exc_info.value.__cause__, FileNotFoundError)
    prepare_mock.assert_not_called()
    run_mock.assert_not_called()


def test_run_errors_raise_flashing_error() -> None:
    tool = BossacTool()
    tool._run([sys.executable, "-c", ""])
    with pytest.raises(FlashingError):
        tool._run([sys.executable, "-c", "raise SystemExit(1)"])
    with pytest.raises(FlashingError):
        tool._run(["/nonexistent-ayab-tool"])


def test_run_timeout_kills_the_tool() -> None:
    tool = BossacTool()
    tool.timeout = 0.5
    start = time.monotonic()
    with pytest.raises(FlashingError):
        tool._run([sys.executable, "-c", "import time; time.sleep(30)"])
    assert time.monotonic() - start < 10


def test_esptool_flash(firmware: str) -> None:
    with mock.patch("esptool.main") as main_mock:
        EspTool(chip="esp32c3").flash("Darwin", "PORT", firmware, FakeAppContext())
    main_mock.assert_called_once_with(
        ["--chip", "esp32c3", "--port", "PORT", "write-flash", "0x0", firmware]
    )


def test_esptool_system_exit_raises_flashing_error(firmware: str) -> None:
    # Unmocked: esptool rejects the chip name by raising SystemExit
    tool = EspTool(chip="not-a-chip")
    app_context = FakeAppContext()
    with pytest.raises(FlashingError) as exc_info:
        tool.flash("Darwin", "PORT", firmware, app_context)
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
        EspTool(chip="esp32c3").flash("Darwin", "PORT", firmware, FakeAppContext())
    main_mock.assert_called_once()


def test_esptool_bad_port_raises_flashing_error(firmware: str) -> None:
    # Unmocked: esptool cannot open the port
    tool = EspTool(chip="esp32c3")
    app_context = FakeAppContext()
    with pytest.raises(FlashingError):
        tool.flash("Darwin", "/dev/nonexistent-ayab-port", firmware, app_context)
