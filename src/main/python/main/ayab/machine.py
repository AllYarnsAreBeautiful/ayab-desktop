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
#    Copyright 2013 Christian Obersteiner, Andreas Müller, Christian Gerbrandt
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from PySide6.QtWidgets import QComboBox


class Brand(Enum):
    """Machine manufacturer.

    The values are the `machine_type` keys of `firmware.json`.
    """

    BROTHER = "brother"
    SILVERREED = "silverreed"


@dataclass(frozen=True)
class MachineSpec:
    """Characteristics of a machine type."""

    label: str
    """Name shown in the preferences and in the window title."""
    width: int
    """Number of needles the firmware can select."""
    brand: Brand


class Machine(Enum):
    """Machine configuration class.

    The value of each member is the machine type byte sent in `reqInit`
    (see the AYAB API documentation) and the index of the machine in the
    preferences combo box, which is saved in the settings: do not reorder
    or renumber the members, add new ones at the end.

    @author Tom Price
    @date   July 2020
    """

    KH910_KH950 = 0
    KH900_KH930_KH940_KH965 = 1
    KH270 = 2
    SK500 = 3
    SK_STANDARD_GAUGE = 4
    SK_FINE_GAUGE = 5
    SK_MID_GAUGE = 6
    SK_BULKY = 7

    @property
    def spec(self) -> MachineSpec:
        return _SPECS[self]

    @property
    def label(self) -> str:
        return self.spec.label

    @property
    # number of needles on machine
    def width(self) -> int:
        return self.spec.width

    @property
    def brand(self) -> Brand:
        return self.spec.brand

    @staticmethod
    def add_items(box: QComboBox) -> None:
        """Add items to machine combo box."""
        # in member order, so that the item index is the member value
        for machine in Machine:
            box.addItem(machine.label)


_SPECS: dict[Machine, MachineSpec] = {
    Machine.KH910_KH950: MachineSpec("KH-910, KH-950i", 200, Brand.BROTHER),
    Machine.KH900_KH930_KH940_KH965: MachineSpec(
        "KH-900, KH-930, KH-940, KH-965i", 200, Brand.BROTHER
    ),
    # The last needles don't pattern.
    Machine.KH270: MachineSpec("KH-270", 112, Brand.BROTHER),
    Machine.SK500: MachineSpec("SK500", 200, Brand.SILVERREED),
    # Silver Reed machines other than the SK500, by gauge (needle pitch)
    # 4.5 mm
    Machine.SK_STANDARD_GAUGE: MachineSpec(
        "SK550, SK56x, SK58x, SK840", 200, Brand.SILVERREED
    ),
    # 3.6 mm
    Machine.SK_FINE_GAUGE: MachineSpec("SK570, SK830", 250, Brand.SILVERREED),
    # 6.5 mm
    Machine.SK_MID_GAUGE: MachineSpec("SK860", 150, Brand.SILVERREED),
    # 9 mm
    Machine.SK_BULKY: MachineSpec("SK890", 110, Brand.SILVERREED),
}
