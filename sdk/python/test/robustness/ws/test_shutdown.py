import unittest
from unittest.mock import Mock, patch

from kucoin_universal_sdk.internal.infra.default_ws_client import WebSocketClient
from kucoin_universal_sdk.model.websocket_option import WebSocketClientOption


class ShutdownTest(unittest.TestCase):
    def setUp(self):
        self.client = WebSocketClient(
            Mock(), WebSocketClientOption(), Mock(), Mock(), Mock()
        )
        self.client.close = Mock()
        self.client.dial = Mock()
        self.client.run = Mock()

    def test_stop_does_not_join_reconnect_thread_while_holding_connection_lock(self):
        reconnect_thread = Mock()
        reconnect_thread.join.side_effect = lambda: self.assertFalse(
            self.client.conn_lock.locked()
        )
        self.client.reconnect_thread = reconnect_thread

        self.client.stop()

        reconnect_thread.join.assert_called_once()
        self.client.close.assert_called_once()
        self.client.token_provider.close.assert_called_once()

    def test_stop_before_start(self):
        self.client.stop()

        self.assertTrue(self.client.shutdown.is_set())
        self.client.token_provider.close.assert_called_once()

    def test_shutdown_interrupts_reconnect_backoff(self):
        self.client.reconnecting.set()

        def stop_during_backoff(_):
            self.client.shutdown.set()
            return True

        with patch.object(self.client.shutdown, "wait", side_effect=stop_during_backoff), \
             patch("kucoin_universal_sdk.internal.infra.default_ws_client.time.sleep",
                   side_effect=stop_during_backoff):
            self.client.reconnect_loop()

        self.client.dial.assert_not_called()
        self.client.on_reconnected.assert_not_called()
