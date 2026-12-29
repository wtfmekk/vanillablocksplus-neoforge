"""Only the expected loader warning on a recorded 2.1.0 upgrade can be classified."""
import json
from pathlib import Path
import tempfile
import unittest
from check_logs import audit


class UpgradeWarning(unittest.TestCase):
    def test_filter(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            log = root / "restart-latest.log"
            message = ("[main/WARN] [net.neoforged.neoforge.common.CommonHooks/WP]: "
                       "The following mods have version differences that were not resolved:\n"
                       "vanillablocksplus (version 2.1.0 -> 2.1.0-fixed.1)\nThings may not work well.\n")
            log.write_text(message)
            self.assertEqual(audit(log)["unclassified_lines"], [1])
            receipt = root / "upgrade-hashes.json"
            old = "2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8"
            pair = {"before": old, "after": "2" * 64}
            receipt.write_text(json.dumps(dict(client=pair, server=pair)))
            self.assertEqual(audit(log)["classification"], {"neoforge_version_change_2.1.0_to_fixed.1": 1})
            for other in [message.replace("2.1.0-fixed.1", "2.1.0-fixed.2"),
                          message.replace("Things may", "another_mod (version 0 -> 2)\nThings may"),
                          message.replace("vanillablocksplus", "unrelated"), message.replace("WARN", "ERROR")]:
                log.write_text(other)
                self.assertEqual(audit(log)["unclassified_lines"], [1])
            log.write_text(message)
            receipt.write_text(json.dumps(dict(client=pair, server=pair | {"after": "3" * 64})))
            self.assertEqual(audit(log)["unclassified_lines"], [1])


if __name__ == "__main__":
    unittest.main()
