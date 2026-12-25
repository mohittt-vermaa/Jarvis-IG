from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from jarvis_ig.ig_bot import BotConfig, load_config, parse_args, reset_config, save_config


class BotConfigTests(unittest.TestCase):
    def test_defaults_and_polite_limits_are_enforced(self) -> None:
        config = BotConfig.from_mapping(
            {
                "username": "@example",
                "password": "not-a-real-password",
                "poll_interval": 1,
                "delay_min": 1,
                "delay_max": 2,
            }
        )

        self.assertEqual(config.username, "example")
        self.assertEqual(config.poll_interval, 20)
        self.assertEqual(config.delay_min, 4)
        self.assertEqual(config.delay_max, 12)
        self.assertTrue(config.only_new_threads)

    def test_invalid_saved_values_fall_back_safely(self) -> None:
        config = BotConfig.from_mapping(
            {
                "username": "example",
                "password": "not-a-real-password",
                "auto_reply": "",
                "poll_interval": "soon",
                "delay_min": None,
                "delay_max": "later",
            }
        )

        self.assertIn("Thanks for messaging me", config.auto_reply)
        self.assertEqual((config.poll_interval, config.delay_min, config.delay_max), (20, 4, 12))

    def test_save_load_and_reset_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            config = BotConfig(username="example", password="not-a-real-password")

            save_config(config, path)

            self.assertEqual(load_config(path)["username"], "example")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["poll_interval"], 20)
            self.assertTrue(reset_config(path))
            self.assertFalse(path.exists())
            self.assertFalse(reset_config(path))

    def test_load_config_rejects_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(load_config(path), {})

    def test_reset_flag_parsing(self) -> None:
        self.assertTrue(parse_args(["--reset"]).reset)
        self.assertFalse(parse_args([]).reset)


if __name__ == "__main__":
    unittest.main()
