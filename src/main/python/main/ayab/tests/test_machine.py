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

import os
import unittest

from PySide6.QtWidgets import QApplication, QComboBox

from ..machine import Brand, Machine


class TestMachine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_values_match_api(self):
        # machine type byte of reqInit, see the AYAB API documentation
        assert Machine.KH910_KH950.value == 0
        assert Machine.KH900_KH930_KH940_KH965.value == 1
        assert Machine.KH270.value == 2
        assert Machine.SK500.value == 3
        assert Machine.SK_OTHER.value == 4

    def test_values_are_contiguous(self):
        # the combo box index saved in the preferences is the member value
        assert [m.value for m in Machine] == list(range(len(Machine)))

    def test_every_machine_has_a_spec(self):
        for machine in Machine:
            assert machine.label
            assert machine.width > 0

    def test_width(self):
        assert Machine.KH910_KH950.width == 200
        assert Machine.KH900_KH930_KH940_KH965.width == 200
        assert Machine.KH270.width == 112
        assert Machine.SK500.width == 200
        assert Machine.SK_OTHER.width == 200

    def test_brand(self):
        assert Machine.KH910_KH950.brand == Brand.BROTHER
        assert Machine.KH900_KH930_KH940_KH965.brand == Brand.BROTHER
        assert Machine.KH270.brand == Brand.BROTHER
        assert Machine.SK500.brand == Brand.SILVERREED
        assert Machine.SK_OTHER.brand == Brand.SILVERREED

    def test_add_items(self):
        box = QComboBox()
        Machine.add_items(box)
        assert box.count() == len(Machine)
        for machine in Machine:
            assert box.itemText(machine.value) == machine.label
