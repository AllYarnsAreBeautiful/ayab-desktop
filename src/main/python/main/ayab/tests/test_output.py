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


import csv
import os
import unittest
from unittest.mock import Mock

from ..engine.output import WAIT_FOR_INIT_MESSAGES, FeedbackHandler, Output
from ..machine import Brand, Machine

TRANSLATIONS = os.path.join(
    os.path.dirname(__file__),
    "../../../../resources/base/ayab/translations/ayab-translation-master.tsv",
)


class TestFeedbackHandler(unittest.TestCase):
    def setUp(self):
        self.parent = Mock()
        self.config = Mock()
        self.feedback = FeedbackHandler(self.parent, self.config)

    def notification(self) -> str:
        text, _log = self.parent.signal_receiver.notifier.emit.call_args.args
        return str(text)

    def test_every_brand_has_a_wait_for_init_message(self):
        for brand in Brand:
            assert WAIT_FOR_INIT_MESSAGES[brand]

    def test_wait_for_init_message_depends_on_brand(self):
        for machine in Machine:
            with self.subTest(machine=machine):
                self.config.machine = machine
                self.feedback.handle(Output.WAIT_FOR_INIT)
                assert self.notification() == WAIT_FOR_INIT_MESSAGES[machine.brand]

    def test_brother_message_mentions_kc_mode(self):
        self.config.machine = Machine.KH270
        self.feedback.handle(Output.WAIT_FOR_INIT)
        assert "KC-I" in self.notification()

    def test_silverreed_message_does_not_mention_kc_mode(self):
        self.config.machine = Machine.SK500
        self.feedback.handle(Output.WAIT_FOR_INIT)
        assert "KC-I" not in self.notification()

    def test_wait_for_init_messages_are_in_translations(self):
        with open(TRANSLATIONS, encoding="utf-8", newline="") as tsv:
            rows = csv.reader(tsv, delimiter="\t", quoting=csv.QUOTE_NONE)
            sources = {(row[0], row[1]) for row in rows if len(row) > 1}
        for message in WAIT_FOR_INIT_MESSAGES.values():
            assert ("Notifications", message) in sources
