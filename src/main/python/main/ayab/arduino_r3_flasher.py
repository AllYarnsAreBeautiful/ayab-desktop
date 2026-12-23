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

"""Flashing the Arduino Uno R3 through its bootloader.

The bootloader of the Uno R3 (Optiboot) implements the subset of the
STK500 version 1 protocol used by `avrdude -c arduino`: this module
replaces avrdude for it, using pyserial only.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Protocol
import logging
import time

import serial
from intelhex import IntelHex

# STK500v1 protocol constants (Atmel application note AVR061)
STK_OK = 0x10
STK_INSYNC = 0x14
CRC_EOP = 0x20
STK_GET_SYNC = 0x30
STK_ENTER_PROGMODE = 0x50
STK_LEAVE_PROGMODE = 0x51
STK_LOAD_ADDRESS = 0x55
STK_PROG_PAGE = 0x64
STK_READ_PAGE = 0x74
STK_READ_SIGN = 0x75
# Memory type of the PROG_PAGE and READ_PAGE commands
MEMTYPE_FLASH = ord("F")


class Stk500Error(Exception):
    """Raised when talking to the bootloader fails."""


@dataclass(frozen=True)
class AvrDevice:
    """An AVR microcontroller, as seen by its bootloader."""

    name: str
    signature: bytes
    # Flash size available to the application: the bootloader is excluded
    flash_size: int
    page_size: int


# The Optiboot bootloader of the Uno R3 takes the last 512 bytes
ATMEGA328P = AvrDevice(
    name="ATmega328P",
    signature=bytes.fromhex("1e950f"),
    flash_size=32 * 1024 - 512,
    page_size=128,
)


class SerialPort(Protocol):
    """The part of `serial.Serial` used by `Stk500v1`."""

    dtr: bool
    rts: bool

    def write(self, data: bytes, /) -> int | None: ...

    def read(self, size: int = 1, /) -> bytes: ...

    def reset_input_buffer(self) -> None: ...


class Stk500v1:
    """Programmer talking to an Arduino bootloader over a serial port."""

    sync_attempts = 10

    def __init__(self, port: SerialPort, sleep: Callable[[float], None] = time.sleep):
        self._port = port
        self._sleep = sleep
        self._logger = logging.getLogger(type(self).__name__)

    def reset(self) -> None:
        """Reset the board through DTR/RTS, starting its bootloader."""
        # Same timings as avrdude
        self._port.dtr = self._port.rts = False
        self._sleep(0.25)
        self._port.dtr = self._port.rts = True
        self._sleep(0.05)
        self._port.reset_input_buffer()

    def sync(self) -> None:
        """Wait for the bootloader to answer."""
        for attempt in range(1, self.sync_attempts + 1):
            self._port.reset_input_buffer()
            try:
                self._command(bytes([STK_GET_SYNC]))
                return
            except Stk500Error as e:
                self._logger.debug("Sync attempt %d failed: %s", attempt, e)
        raise Stk500Error(
            "The bootloader does not answer: check the port and the controller"
        )

    def read_signature(self) -> bytes:
        return self._command(bytes([STK_READ_SIGN]), 3)

    def enter_programming_mode(self) -> None:
        self._command(bytes([STK_ENTER_PROGMODE]))

    def leave_programming_mode(self) -> None:
        """Also starts the application."""
        self._command(bytes([STK_LEAVE_PROGMODE]))

    def write_page(self, address: int, data: bytes) -> None:
        self._load_address(address)
        self._command(
            bytes([STK_PROG_PAGE, *len(data).to_bytes(2, "big"), MEMTYPE_FLASH]) + data
        )

    def read_page(self, address: int, size: int) -> bytes:
        self._load_address(address)
        return self._command(
            bytes([STK_READ_PAGE, *size.to_bytes(2, "big"), MEMTYPE_FLASH]), size
        )

    def _load_address(self, address: int) -> None:
        # Flash addresses are word addresses, little-endian
        word = address // 2
        self._command(bytes([STK_LOAD_ADDRESS, *word.to_bytes(2, "little")]))

    def _command(self, command: bytes, response_length: int = 0) -> bytes:
        """Send a command, return the response between INSYNC and OK."""
        self._port.write(command + bytes([CRC_EOP]))
        response = self._port.read(response_length + 2)
        if len(response) < response_length + 2:
            raise Stk500Error(
                f"Command 0x{command[0]:02x}: timeout, received {response.hex()!r}"
            )
        if response[0] != STK_INSYNC or response[-1] != STK_OK:
            raise Stk500Error(
                f"Command 0x{command[0]:02x}: unexpected response {response.hex()!r}"
            )
        return response[1:-1]


def flash_image(programmer: Stk500v1, device: AvrDevice, image: bytes) -> None:
    """Write the image to the flash of the device, then verify it.

    Pages without data are left untouched, like `avrdude -D` does.

    Raises:
        Stk500Error: if flashing fails
    """
    image = image.rstrip(b"\xff")
    if not image:
        raise Stk500Error("Firmware image has no data to flash")
    if len(image) > device.flash_size:
        raise Stk500Error(
            f"Firmware too large: {len(image)} bytes, "
            f"{device.name} has {device.flash_size}"
        )
    size = device.page_size
    pages = [
        (address, image[address : address + size].ljust(size, b"\xff"))
        for address in range(0, len(image), size)
    ]
    pages = [(address, page) for address, page in pages if page != b"\xff" * size]

    programmer.reset()
    programmer.sync()
    signature = programmer.read_signature()
    if signature != device.signature:
        raise Stk500Error(
            f"Unexpected device signature {signature.hex()}: "
            f"expected {device.signature.hex()} ({device.name})"
        )
    programmer.enter_programming_mode()
    for address, page in pages:
        programmer.write_page(address, page)
    for address, page in pages:
        if programmer.read_page(address, size) != page:
            raise Stk500Error(f"Verification failed at address 0x{address:04x}")
    programmer.leave_programming_mode()


def flash_hex_file(
    port_name: str, firmware_path: str, device: AvrDevice, baudrate: int = 115200
) -> None:
    """Flash an Intel HEX firmware through the bootloader on a serial port.

    Raises:
        Stk500Error: if flashing fails
        intelhex.IntelHexError: if the firmware is not valid Intel HEX
        OSError: if the firmware or the port cannot be opened
    """
    hex_file = IntelHex(firmware_path)
    # Checked before building the image, which spans from address 0 to the
    # last address: a firmware for another target could make it huge
    last_address = hex_file.maxaddr()
    if last_address is not None and last_address >= device.flash_size:
        raise Stk500Error(
            f"Firmware too large: data up to address 0x{last_address:x}, "
            f"{device.name} has {device.flash_size} bytes"
        )
    # Unwritten bytes are 0xFF, like erased flash
    image = hex_file.tobinstr(start=0)
    # Reads and writes both time out, so that flashing always ends, even
    # when the board stops responding. serial.SerialException (including
    # timeouts) is an OSError.
    with serial.Serial(port_name, baudrate, timeout=1, write_timeout=1) as port:
        flash_image(Stk500v1(port), device, image)
