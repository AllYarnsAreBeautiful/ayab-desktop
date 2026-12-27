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
#    https://github.com/AllYarnsAreBeautiful/ayab-desktop
"""Tests for the knitting engine thread."""

import threading
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from serial import SerialException
from websockets.sync.server import ServerConnection, serve

from ..engine import engine as engine_module
from ..engine.engine_fsm import Operation
from ..engine.websocketserial import WebsocketSerial
from ..machine import Machine
from ..signal_receiver import SignalReceiver

PORT = "/dev/ttyFAKE"


@pytest.fixture(scope="module")
def qt_app() -> Iterator[QCoreApplication]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        # No display is needed (nor available in CI)
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
        yield QApplication.instance() or QApplication([])


@pytest.mark.parametrize(
    "operation, failing_call", [(Operation.KNIT, "read"), (Operation.TEST, "write")]
)
def test_lost_serial_port_finishes_operation(
    qt_app: QCoreApplication, operation: Operation, failing_call: str
) -> None:
    window = QWidget()
    receiver = SignalReceiver()
    prefs = mock.Mock()
    prefs.value.return_value = Machine.KH910_KH950.value
    parent = SimpleNamespace(
        signal_receiver=receiver,
        prefs=prefs,
        ui=SimpleNamespace(dock_container_layout=QVBoxLayout(window)),
    )
    notifications: list[str] = []
    finished: list[Operation] = []
    receiver.notifier.connect(lambda text, log: notifications.append(text))
    receiver.operation_finisher.connect(finished.append)

    with (
        mock.patch.object(engine_module, "MdnsBrowser"),
        mock.patch("serial.Serial") as serial_class,
    ):
        port = serial_class.return_value
        port.is_open = True
        port.read.return_value = b""
        port.in_waiting = 0
        getattr(port, failing_call).side_effect = SerialException("device lost")

        engine = engine_module.Engine(cast(Any, parent))
        engine.ui.serial_port_dropdown.addItem(PORT)
        engine.ui.serial_port_dropdown.setCurrentText(PORT)
        engine.pattern = mock.MagicMock(pat_start_needle=0, pat_width=10, pat_height=10)
        engine.run(operation)

    assert notifications[-1] == "Lost connection to the machine."
    assert finished == [operation]
    port.close.assert_called_once()


def test_websocket_read_reports_a_closed_connection() -> None:
    def handler(connection: ServerConnection) -> None:
        connection.send(b"ab")

    with serve(handler, "127.0.0.1", 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.socket.getsockname()[1]
        ws = WebsocketSerial(f"ws://127.0.0.1:{port}", timeout=5)
        assert ws.read(2) == b"ab"
        with pytest.raises(ConnectionError):
            ws.read(1)
        ws.close()
        server.shutdown()
