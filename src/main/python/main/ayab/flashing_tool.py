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

"""Flashing tools for various microcontroller types."""

from __future__ import annotations
from abc import ABC, abstractmethod
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from subprocess import (
    check_output,
    CalledProcessError,
    DEVNULL,
    STDOUT,
    TimeoutExpired,
)
from typing import TYPE_CHECKING, Any, Callable, Optional
import logging
import os
import platform
import shutil
import subprocess
import time

import serial

if TYPE_CHECKING:
    from typing import Protocol

    class AppContext(Protocol):
        def get_resource(self, path: str) -> str: ...

else:
    AppContext = Any


class FlashingError(Exception):
    """Raised when flashing a firmware fails."""


def is_valid_firmware(firmware_path: str) -> bool:
    """Whether the firmware file exists and is not empty."""
    return os.path.exists(firmware_path) and os.path.getsize(firmware_path) > 0


class FlashingTool(ABC):
    """Abstract base class for flashing tools."""

    def __init__(self) -> None:
        self._logger = logging.getLogger(type(self).__name__)

    @abstractmethod
    def flash(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> None:
        """Flash the firmware to the controller connected to the port.

        Args:
            os_name: The operating system name ('Windows', 'Linux', 'Darwin')
            port: The serial port to flash to
            firmware_path: Full path to the firmware file
            app_context: The application context for resource access

        Raises:
            FlashingError: if flashing failed (details are logged)
        """


class ExecutableFlashingTool(FlashingTool):
    """Abstract base class for flashing tools running an external executable.

    The executables are bundled in `ayab/firmware/` as `<name>.exe` (Windows),
    `<name>_mac` (macOS) and `<name>_linux` (Linux x86_64). On other Linux
    architectures, the executable is looked up in PATH.
    """

    # Base name of the executable
    name: str
    # Timeout of the flashing command, in seconds
    timeout: float = 10

    @abstractmethod
    def generate_command(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> Optional[list[str]]:
        """Build the flashing command, or None if the executable is not found."""

    def prepare(self, port: str) -> None:
        """Hook run before the flashing command."""

    def flash(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> None:
        try:
            command = self.generate_command(os_name, port, firmware_path, app_context)
        except FileNotFoundError as e:  # raised by get_resource()
            raise FlashingError(f"{self.name}: missing resource: {e}") from e
        if command is None:
            raise FlashingError(f"{self.name} not found")
        self.prepare(port)
        self._run(command)

    def _run(self, command: list[str]) -> None:
        self._logger.debug("Running: %s", command)
        try:
            # No shell: on timeout, it would be killed instead of the tool
            output = check_output(
                command,
                stdin=DEVNULL,
                stderr=STDOUT,
                timeout=self.timeout,
                # Do not open a console window on Windows
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (CalledProcessError, TimeoutExpired) as e:
            self._logger.error("%s output: %r", self.name, e.output)
            raise FlashingError(f"{self.name} failed: {e}") from e
        except OSError as e:
            raise FlashingError(f"{self.name} failed: {e!r}") from e
        self._logger.debug("%s output: %r", self.name, output)

    @staticmethod
    def is_bundled(os_name: str) -> bool:
        """Whether a bundled executable is used on this machine."""
        if os_name == "Linux":
            return platform.machine() in ("x86_64", "AMD64")
        return os_name in ("Windows", "Darwin")

    def _get_tool_path(self, os_name: str, app_context: AppContext) -> Optional[str]:
        """Get the path to the executable, or None if not found."""
        if self.is_bundled(os_name):
            suffixes = {"Windows": ".exe", "Darwin": "_mac", "Linux": "_linux"}
            return app_context.get_resource(
                f"ayab/firmware/{self.name}{suffixes[os_name]}"
            )
        if os_name == "Linux":
            # No bundled executable for this architecture: look in PATH
            return shutil.which(self.name)
        return None


class AvrDudeTool(ExecutableFlashingTool):
    """Flashing tool for AVR microcontrollers (Arduino Uno, etc.)."""

    name = "avrdude"

    def __init__(self, device: str, programmer: str):
        """Initialize AVRDUDE tool.

        Args:
            device: The AVR device name (e.g., 'atmega328p')
            programmer: The programmer type (e.g., 'arduino')
        """
        super().__init__()
        self.device = device
        self.programmer = programmer

    def generate_command(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> Optional[list[str]]:
        tool_path = self._get_tool_path(os_name, app_context)
        if tool_path is None:
            return None

        command = [tool_path, "-p", self.device, "-c", self.programmer]
        command += ["-P", port, "-b115200", "-D", f"-Uflash:w:{firmware_path}:i"]

        # The bundled binaries (all the same avrdude version) share one config
        # file; a system avrdude found in PATH uses its own.
        if self.is_bundled(os_name):
            conf_path = app_context.get_resource("ayab/firmware/avrdude.conf")
            command += ["-C", conf_path]

        return command


class BossacTool(ExecutableFlashingTool):
    """Flashing tool for the Renesas RA4M1 of the Arduino UNO R4 WiFi.

    Same procedure as the Arduino IDE (ArduinoCore-renesas, `unor4wifi`): a
    "1200 bps touch" on the serial port makes the ESP32-S3 USB bridge reset
    the RA4M1 into its bootloader, then bossac (Arduino fork) writes the
    `.bin` firmware through the bridge. The port does not change.
    """

    name = "bossac"
    timeout = 60

    def __init__(self, bootloader_delay: float = 1.0):
        """Initialize BOSSAC tool.

        Args:
            bootloader_delay: Seconds to wait after the 1200 bps touch for
                the bootloader to start
        """
        super().__init__()
        self.bootloader_delay = bootloader_delay

    def generate_command(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> Optional[list[str]]:
        tool_path = self._get_tool_path(os_name, app_context)
        if tool_path is None:
            return None

        return [tool_path, f"--port={port}", "-U", "-e", "-w", firmware_path, "-R"]

    def prepare(self, port: str) -> None:
        """Enter the bootloader."""
        self.touch_1200bps(port)
        time.sleep(self.bootloader_delay)

    def touch_1200bps(self, port: str) -> None:
        """Open and close the port at 1200 bps to enter the bootloader."""
        self._logger.debug("1200 bps touch on %s", port)
        try:
            with serial.Serial(port, 1200) as s:
                s.dtr = False
        # Not only SerialException: pyserial lets OSError and termios.error
        # through, e.g. if the board disconnects during the touch
        except Exception as e:
            raise FlashingError(f"1200 bps touch on {port} failed: {e}") from e


class EspTool(FlashingTool):
    """Flashing tool for Espressif microcontrollers (ESP32-C3, etc.).

    esptool is a Python dependency, called in-process: `python -m esptool`
    cannot be used, because in the packaged app `sys.executable` is AYAB.

    The firmware must be a merged image (bootloader, partition table and
    application), as it is written at the start of the flash by default.
    """

    def __init__(self, chip: str, address: str = "0x0"):
        """Initialize esptool.

        Args:
            chip: The esptool chip name (e.g., 'esp32c3')
            address: The flash address to write the firmware to
        """
        super().__init__()
        self.chip = chip
        self.address = address

    def generate_args(self, port: str, firmware_path: str) -> list[str]:
        """Build the esptool command line arguments."""
        return [
            "--chip",
            self.chip,
            "--port",
            port,
            "write-flash",
            self.address,
            firmware_path,
        ]

    def flash(
        self,
        os_name: str,
        port: str,
        firmware_path: str,
        app_context: AppContext,
    ) -> None:
        args = self.generate_args(port, firmware_path)
        self._logger.debug("Running: esptool %s", args)
        # Besides logging the output, the redirection gives esptool valid
        # streams: they are None in the packaged (windowed) app.
        output = StringIO()
        try:
            with redirect_stdout(output), redirect_stderr(output):
                import esptool  # slow to import, only needed here

                esptool.main(args)
        # esptool raises SystemExit on usage errors: it must not quit AYAB
        except (Exception, SystemExit) as e:
            self._logger.error("esptool output: %s", output.getvalue())
            raise FlashingError(f"esptool failed: {e!r}") from e
        self._logger.debug("esptool output: %s", output.getvalue())


# Flashing tools by controller key (see `firmware.json`)
_TOOLS: dict[str, Callable[[], FlashingTool]] = {
    "uno": lambda: AvrDudeTool(device="atmega328p", programmer="arduino"),
    "r4_wifi": BossacTool,
    "esp32c3": lambda: EspTool(chip="esp32c3"),
}


def create_tool(controller_key: str) -> Optional[FlashingTool]:
    """Create the flashing tool for a controller, or None if it is unknown."""
    tool = _TOOLS.get(controller_key)
    return tool() if tool else None
