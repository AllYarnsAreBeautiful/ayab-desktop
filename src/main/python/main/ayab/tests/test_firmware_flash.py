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

import json
import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import pytest
from PySide6.QtCore import QCoreApplication, QItemSelectionModel, Qt, QTimer
from PySide6.QtWidgets import QApplication

from .. import firmware_flash, utils
from ..firmware_flash import FirmwareFlash
from ..machine import Brand, Machine

# src/main/resources/base
RESOURCES = Path(__file__).parents[4] / "resources" / "base"


@pytest.fixture(scope="module")
def qt_app() -> Iterator[QCoreApplication]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        # No display is needed (nor available in CI)
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
        yield QApplication.instance() or QApplication([])


class Prefs:
    """Preferences with only the machine setting."""

    def __init__(self) -> None:
        self.machine = Machine.KH910_KH950

    def value(self, var: str) -> int:
        assert var == "machine"
        return self.machine.value


@pytest.fixture
def prefs() -> Prefs:
    return Prefs()


@pytest.fixture
def dialog(qt_app: QCoreApplication, prefs: Prefs) -> FirmwareFlash:
    app_context = SimpleNamespace(get_resource=lambda path: str(RESOURCES / path))
    parent = SimpleNamespace(app_context=app_context, prefs=prefs)
    dialog = FirmwareFlash(cast(Any, parent))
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


def test_every_brand_has_firmwares() -> None:
    with open(RESOURCES / "ayab" / "firmware" / "firmware.json") as data_file:
        machine_types = json.load(data_file)["machine_type"]
    for brand in Brand:
        assert brand.value in machine_types


@pytest.mark.parametrize("machine", list(Machine))
def test_opening_selects_brand_of_preferred_machine(
    dialog: FirmwareFlash, prefs: Prefs, machine: Machine
) -> None:
    prefs.machine = machine
    reopen(dialog, ["PORT"])
    assert dialog.ui.machine_combo_box.currentData() == machine.brand.value
    assert dialog.ui.controller_list.count() > 0


def test_reopening_follows_preferences(dialog: FirmwareFlash, prefs: Prefs) -> None:
    prefs.machine = Machine.SK500
    reopen(dialog, ["PORT"])
    assert dialog.ui.machine_combo_box.currentData() == "silverreed"

    prefs.machine = Machine.KH270
    reopen(dialog, ["PORT"])
    assert dialog.ui.machine_combo_box.currentData() == "brother"


def test_brand_can_still_be_changed_after_opening(
    dialog: FirmwareFlash, prefs: Prefs
) -> None:
    prefs.machine = Machine.KH270
    reopen(dialog, ["PORT"])
    dialog.ui.machine_combo_box.setCurrentIndex(
        dialog.ui.machine_combo_box.findData("silverreed")
    )
    assert dialog.ui.machine_combo_box.currentData() == "silverreed"
    assert dialog.ui.controller_list.item(0).data(Qt.ItemDataRole.UserRole) == "esp32c3"


def downloaded_firmware() -> Any:
    """Let the firmware validation pass: the firmwares are not versioned
    (they are only downloaded by `mise run firmware`)."""
    return mock.patch.object(firmware_flash, "is_valid_firmware", return_value=True)


def test_flash_runs_in_a_worker_thread(dialog: FirmwareFlash) -> None:
    ui = dialog.ui
    ui.machine_combo_box.setCurrentIndex(1)
    ui.controller_list.setCurrentRow(0)
    ui.firmware_list.setCurrentRow(0)
    dialog.show()
    seen: dict[str, Any] = {}
    gui_checked = threading.Event()

    def check_gui() -> None:
        # Runs in the GUI thread while flashing: the event loop is running,
        # but the dialog can neither be used nor closed
        seen["enabled"] = dialog.isEnabled()
        dialog.reject()
        seen["visible"] = dialog.isVisible()
        gui_checked.set()

    def flash(args: list[str]) -> None:
        seen["worker"] = threading.current_thread() is not threading.main_thread()
        assert gui_checked.wait(timeout=5)

    QTimer.singleShot(0, check_gui)
    with (
        downloaded_firmware(),
        mock.patch("esptool.main", side_effect=flash) as main_mock,
        mock.patch.object(utils, "display_blocking_popup") as popup_mock,
    ):
        assert dialog.execute_flash_command()
    main_mock.assert_called_once()
    assert seen == {"worker": True, "enabled": False, "visible": True}
    assert dialog.isEnabled()
    popup_mock.assert_called_once_with("Flashing done!")


@pytest.mark.parametrize("error", [RuntimeError("esptool"), ValueError("bug")])
def test_flash_error_in_worker_is_reported(
    dialog: FirmwareFlash, error: Exception
) -> None:
    ui = dialog.ui
    ui.machine_combo_box.setCurrentIndex(1)
    ui.controller_list.setCurrentRow(0)
    ui.firmware_list.setCurrentRow(0)
    with (
        downloaded_firmware(),
        mock.patch("esptool.main", side_effect=error) as main_mock,
        mock.patch.object(utils, "display_blocking_popup") as popup_mock,
    ):
        assert not dialog.execute_flash_command()
    # The error comes from the tool, not from the firmware validation
    main_mock.assert_called_once()
    popup_mock.assert_called_once_with(mock.ANY, "error")
    assert dialog.isEnabled()
    assert ui.flash_firmware.isEnabled()
