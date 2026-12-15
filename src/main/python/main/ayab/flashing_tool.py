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
from functools import partial
from typing import Callable, Optional
import logging
import os

from intelhex import IntelHexError

from .arduino_r3_flasher import ATMEGA328P, AvrDevice, Stk500Error, flash_hex_file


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
    def flash(self, port: str, firmware_path: str) -> None:
        """Flash the firmware to the controller connected to the port.

        Args:
            port: The serial port to flash to
            firmware_path: Full path to the firmware file

        Raises:
            FlashingError: if flashing failed (details are logged)
        """


class ArduinoR3Tool(FlashingTool):
    """Flashing tool for AVR microcontrollers with an Arduino bootloader.

    Speaks the bootloader protocol (STK500v1) in-process, through pyserial.
    """

    def __init__(self, device: AvrDevice):
        """Initialize the AVR flashing tool.

        Args:
            device: The AVR microcontroller (e.g., `arduino_r3_flasher.ATMEGA328P`)
        """
        super().__init__()
        self.device = device

    def flash(self, port: str, firmware_path: str) -> None:
        self._logger.debug("Flashing %s on %s", firmware_path, port)
        try:
            flash_hex_file(port, firmware_path, self.device)
        except (Stk500Error, IntelHexError, OSError) as e:
            raise FlashingError(f"Flashing {self.device.name} failed: {e}") from e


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

    def flash(self, port: str, firmware_path: str) -> None:
        args = self.generate_args(port, firmware_path)
        self._logger.debug("Running: esptool %s", args)
        # Besides logging the output, the redirection gives esptool valid
        # streams: they are None in the packaged (windowed) app.
        output = StringIO()
        try:
            with redirect_stdout(output), redirect_stderr(output):
                import esptool  # slow to import, only needed here

                esptool.main(args)
        # esptool raises SystemExit on usage errors: it must not quit AYAB,
        # so it is deliberately turned into a FlashingError (Sonar python:S5754)
        except (Exception, SystemExit) as e:  # NOSONAR
            self._logger.error("esptool output: %s", output.getvalue())
            raise FlashingError(f"esptool failed: {e!r}") from e
        self._logger.debug("esptool output: %s", output.getvalue())


# Flashing tools by controller key (see `firmware.json`)
_TOOLS: dict[str, Callable[[], FlashingTool]] = {
    "uno": partial(ArduinoR3Tool, ATMEGA328P),
    "esp32c3": partial(EspTool, chip="esp32c3"),
}


def create_tool(controller_key: str) -> Optional[FlashingTool]:
    """Create the flashing tool for a controller, or None if it is unknown."""
    tool = _TOOLS.get(controller_key)
    return tool() if tool else None
