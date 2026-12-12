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

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import pytest
from PySide6.QtCore import QCoreApplication, QItemSelectionModel
from PySide6.QtWidgets import QApplication

from .. import utils
from ..firmware_flash import FirmwareFlash

# src/main/resources/base
RESOURCES = Path(__file__).parents[4] / "resources" / "base"


@pytest.fixture(scope="module")
def qt_app() -> Iterator[QCoreApplication]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        # No display is needed (nor available in CI)
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
        yield QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(qt_app: QCoreApplication) -> FirmwareFlash:
    app_context = SimpleNamespace(get_resource=lambda path: str(RESOURCES / path))
    dialog = FirmwareFlash(cast(Any, SimpleNamespace(app_context=app_context)))
    dialog.ui.port_combo_box.addItem("PORT")
    return dialog


def reopen(dialog: FirmwareFlash, ports: list[str]) -> None:
    """Close the dialog like the Esc key, then open it with these ports."""
    dialog.reject()
    with mock.patch.object(
        utils, "get_serial_ports", return_value=[(port,) for port in ports]
    ):
        dialog.open()


def test_initial_machine_controllers_are_loaded(dialog: FirmwareFlash) -> None:
    assert dialog.ui.machine_combo_box.currentData() == "brother"
    assert dialog.ui.controller_list.count() == 1
    assert not dialog.ui.flash_firmware.isEnabled()


def test_changing_selection_resets_firmware(dialog: FirmwareFlash) -> None:
    ui = dialog.ui
    ui.machine_combo_box.setCurrentIndex(1)
    for row in range(ui.controller_list.count()):
        # Like keyboard navigation: no click
        ui.controller_list.setCurrentRow(row)
        assert not ui.flash_firmware.isEnabled()
        assert ui.firmware_list.selectedItems() == []
        ui.firmware_list.setCurrentRow(0)
        assert ui.flash_firmware.isEnabled()

    ui.machine_combo_box.setCurrentIndex(0)
    assert ui.firmware_list.count() == 0
    assert not ui.flash_firmware.isEnabled()


def test_unselected_current_controller_is_ignored(dialog: FirmwareFlash) -> None:
    # A list getting the keyboard focus has a current item, not highlighted
    dialog.ui.controller_list.setCurrentRow(
        0, QItemSelectionModel.SelectionFlag.NoUpdate
    )
    assert dialog.ui.controller_list.currentItem() is not None
    assert dialog.ui.firmware_list.count() == 0


def test_flash_selected_firmware_twice(dialog: FirmwareFlash) -> None:
    ui = dialog.ui
    ui.machine_combo_box.setCurrentIndex(1)
    with (
        mock.patch.object(dialog, "_flash", return_value=True) as flash_mock,
        mock.patch("platform.system", return_value="Darwin"),
        mock.patch.object(utils, "display_blocking_popup"),
    ):
        # The same controller can be selected again after a successful flash
        for _ in range(2):
            ui.controller_list.setCurrentRow(0)
            ui.firmware_list.setCurrentRow(0)
            assert dialog.execute_flash_command()
            assert ui.firmware_list.count() == 0
            assert not ui.flash_firmware.isEnabled()
    expected = mock.call("Darwin", "esp32c3", "silverreed/firmware-esp32c3.bin")
    assert flash_mock.call_args_list == [expected, expected]


def test_reopening_updates_flash_availability(dialog: FirmwareFlash) -> None:
    ui = dialog.ui
    ui.controller_list.setCurrentRow(0)
    ui.firmware_list.setCurrentRow(0)
    assert ui.flash_firmware.isEnabled()

    # The selection is kept, but the board was unplugged, then plugged again
    reopen(dialog, [])
    assert len(ui.firmware_list.selectedItems()) == 1
    assert not ui.flash_firmware.isEnabled()
    reopen(dialog, ["PORT"])
    assert len(ui.firmware_list.selectedItems()) == 1
    assert ui.flash_firmware.isEnabled()
    dialog.reject()


def test_flash_can_be_retried_after_failure(dialog: FirmwareFlash) -> None:
    ui = dialog.ui
    ui.controller_list.setCurrentRow(0)
    ui.firmware_list.setCurrentRow(0)
    with mock.patch.object(dialog, "_flash", return_value=False):
        assert not dialog.execute_flash_command()
    assert ui.flash_firmware.isEnabled()
