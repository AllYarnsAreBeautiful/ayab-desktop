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

from __future__ import annotations
from PySide6.QtCore import QCoreApplication, QEventLoop, QThread, Qt
from PySide6.QtWidgets import QDialog, QListWidget, QListWidgetItem

import json
import logging
import os
import platform

from .firmware_flash_gui import Ui_Firmware
from .flashing_tool import create_tool, is_valid_firmware
from .machine import Brand, Machine
from . import utils
from typing import TYPE_CHECKING, Any, Callable, Optional

if TYPE_CHECKING:
    from .ayab import GuiMain

# press Esc to Quit dialog
# press Return to Flash firmware


class FirmwareFlash(QDialog):
    port: str

    # User-friendly names for machines
    machine_display_names = {
        "brother": "Brother",
        "silverreed": "Silverreed",
    }

    # User-friendly names for controllers
    controller_display_names = {
        "uno": "Arduino Uno R3",
        "esp32c3": "ESP32-C3",
    }

    def __init__(self, parent: GuiMain):
        # TODO: add creator that does not depend from super to ease testing.
        super().__init__()
        self.__flashing = False
        self.__logger = logging.getLogger(type(self).__name__)
        self.__app_context = parent.app_context
        self.__prefs = parent.prefs

        self.ui = Ui_Firmware()
        self.ui.setupUi(self)
        self.ui.flash_firmware.setEnabled(False)
        self.ui.flash_firmware.setDefault(True)
        self.load_json()

        self.ui.port_combo_box.currentIndexChanged.connect(self.port_selected)
        self.ui.machine_combo_box.currentIndexChanged.connect(self.machine_selected)
        # Selection signals (not clicks) also cover keyboard navigation
        self.ui.controller_list.itemSelectionChanged.connect(self.controller_selected)
        self.ui.firmware_list.itemSelectionChanged.connect(self.firmware_selected)
        self.ui.flash_firmware.clicked.connect(self.execute_flash_command)

        # The combo box was filled before its signal was connected:
        # load the controllers of the initially selected machine
        self.machine_selected()

    def open(self) -> None:
        # Offer the firmwares of the machine set in the preferences
        self.select_brand(Machine(self.__prefs.value("machine")).brand)
        utils.populate_ports(self.ui.port_combo_box)
        self.port_selected()
        self.show()

    def close(self) -> bool:
        """Close dialog and reset the selection."""
        # Also cleans the firmware list. The controller must not stay selected:
        # selecting it again would not reload its firmwares.
        self.ui.controller_list.clearSelection()
        self.accept()
        return True

    def reject(self) -> None:
        """Esc key or window close button: ignored while flashing."""
        if not self.__flashing:
            super().reject()

    def load_json(self) -> None:
        self.json_object = self.parse_json("")
        self.add_items_from_json_object()

    def parse_json(self, json_string: str) -> Any:  # TODO: type me tighter!
        path = self.__app_context.get_resource("ayab/firmware/firmware.json")
        with open(path) as data_file:
            data = json.load(data_file)
        return data

    def add_items_from_json_object(self) -> None:
        self.load_machines()

    def load_machines(self) -> None:
        self.ui.machine_combo_box.clear()
        for machine_key in self.json_object["machine_type"]:
            display_name = self.machine_display_names.get(machine_key, machine_key)
            self.ui.machine_combo_box.addItem(display_name, machine_key)

    def select_brand(self, brand: Brand) -> None:
        """Select the firmwares of a machine brand, if there are any."""
        index = self.ui.machine_combo_box.findData(brand.value)
        if index >= 0:
            self.ui.machine_combo_box.setCurrentIndex(index)

    def machine_selected(self) -> None:
        """Signal on machine_combo_box index changed.

        Triggers loading of controllers.
        """
        self.clean_controller_list()
        self.clean_firmware_list()
        for controller_key in self.__controllers():
            self.add_controller_to_list(controller_key)

    def __controllers(self) -> dict[str, list[dict[str, str]]]:
        """Firmwares of the selected machine, by controller key."""
        machine_key = self.ui.machine_combo_box.currentData()
        machine = self.json_object["machine_type"].get(machine_key, {})
        controllers: dict[str, list[dict[str, str]]] = machine.get("controllers", {})
        return controllers

    def controller_selected(self) -> None:
        """
        Signal on controller_list selection changed.
        Triggers loading of firmwares.
        """
        self.clean_firmware_list()
        controller_key = self.__selected_data(self.ui.controller_list)
        if controller_key is not None:
            for firmware in self.__controllers()[controller_key]:
                self.add_firmware_dict_to_list(firmware)

    def firmware_selected(self) -> None:
        """Signal on firmware_list selection changed."""
        self.update_flash_availability()

    def update_flash_availability(self) -> None:
        """Enable Flash only with a selected firmware and a valid port."""
        firmware_name = self.__selected_data(self.ui.firmware_list)
        self.ui.flash_firmware.setEnabled(
            firmware_name is not None and self.valid_port()
        )

    def valid_port(self) -> bool:
        return self.port != ""

    def port_selected(self) -> None:
        self.port = self.ui.port_combo_box.currentText()
        self.update_flash_availability()

    def clean_controller_list(self) -> None:
        self.ui.controller_list.clear()

    def clean_firmware_list(self) -> None:
        self.ui.firmware_list.clear()
        # `clear()` does not emit `itemSelectionChanged`
        self.ui.flash_firmware.setEnabled(False)

    @staticmethod
    def __selected_data(qlistw: QListWidget) -> Optional[str]:
        """Data of the selected item, or None if there is no selection."""
        items = qlistw.selectedItems()
        return str(items[0].data(Qt.ItemDataRole.UserRole)) if items else None

    def add_controller_to_list(self, controller_key: str) -> None:
        display_name = self.controller_display_names.get(controller_key, controller_key)
        item = QListWidgetItem(display_name)
        item.setData(Qt.ItemDataRole.UserRole, controller_key)
        self.ui.controller_list.addItem(item)

    def add_firmware_dict_to_list(self, firmware: dict[str, str]) -> None:
        # Could add more info to display, such as date.
        version = firmware.get("version", "unspecified version")
        item = QListWidgetItem(version)
        item.setData(Qt.ItemDataRole.UserRole, firmware["file"])
        self.ui.firmware_list.addItem(item)

    def execute_flash_command(self) -> bool:
        controller_key = self.__selected_data(self.ui.controller_list)
        firmware_name = self.__selected_data(self.ui.firmware_list)
        if controller_key is None or firmware_name is None:
            return False  # cannot happen: the button is disabled

        self.ui.flash_firmware.setEnabled(False)
        self.__logger.debug("port " + str(self.port))
        if not self._flash(platform.system(), controller_key, firmware_name):
            self.update_flash_availability()
            return False
        self.__logger.info("Flashing done!")
        utils.display_blocking_popup(
            QCoreApplication.translate("Firmware", "Flashing done!")
        )
        self.close()
        return True

    def _flash(self, os_name: str, controller_name: str, firmware_name: str) -> bool:
        """Flash the firmware with the tool matching the controller."""
        tool = create_tool(controller_name)
        if tool is None:
            self.__logger.error("Unknown controller: %s", controller_name)
            utils.display_blocking_popup(
                QCoreApplication.translate(
                    "Firmware",
                    "Error: Unknown controller '{}'.",
                ).format(controller_name),
                "error",
            )
            return False

        firmware_path = os.path.join(
            self.__app_context.get_resource("ayab/firmware"), firmware_name
        )

        if not is_valid_firmware(firmware_path):
            self.__logger.error("Firmware file not found or empty: %s", firmware_path)
            utils.display_blocking_popup(
                QCoreApplication.translate(
                    "Firmware",
                    "Error flashing firmware: firmware file not found or empty.",
                ),
                "error",
            )
            return False

        error = self._run_in_worker(
            lambda: tool.flash(os_name, self.port, firmware_path, self.__app_context)
        )
        if error is not None:
            self.__logger.error("Error flashing firmware: %r", error)
            utils.display_blocking_popup(
                QCoreApplication.translate(
                    "Firmware",
                    "Error flashing firmware. Check the AYAB log for details.",
                ),
                "error",
            )
            return False
        return True

    def _run_in_worker(self, function: Callable[[], None]) -> Optional[Exception]:
        """Run `function` in a worker thread, keeping the GUI responsive.

        Flashing can take a minute (ESP32-C3). The dialog is disabled
        meanwhile, and the popups are left to the caller, in the GUI thread.
        Returns the exception raised by `function`, if any.
        """
        worker = _Worker(function)
        loop = QEventLoop()
        # Queued: delivered by `loop.exec()`, even if the worker ends before it
        worker.finished.connect(loop.quit)
        self.__flashing = True
        self.setEnabled(False)
        try:
            worker.start()
            loop.exec()
            worker.wait()
        finally:
            self.setEnabled(True)
            self.__flashing = False
        return worker.error


class _Worker(QThread):
    """Thread running a function, keeping the exception it raises."""

    def __init__(self, function: Callable[[], None]):
        super().__init__()
        self.__function = function
        self.error: Optional[Exception] = None

    def run(self) -> None:
        try:
            self.__function()
        # Also unexpected errors: they must not be taken for a success
        except Exception as e:
            self.error = e
