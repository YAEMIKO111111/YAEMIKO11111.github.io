import unittest

import mraf_role


class RoleTests(unittest.TestCase):
    def test_all_seven_role_configs_resolve_with_read_only_contract(self):
        self.assertEqual(len(mraf_role.SKILLS), 7)
        paths = set()
        for role in mraf_role.SKILLS:
            meta, text = mraf_role.describe(role)
            self.assertEqual(meta["runtime"], "standalone_codex_cli")
            self.assertEqual(meta["sandbox"], "read-only")
            self.assertEqual(meta["human_approval"], "not_recorded")
            self.assertEqual(meta["role"], role)
            self.assertIn("Do not write project files", text)
            self.assertIn("Do not write project files, request escalation", text)
            paths.update(meta["skills"])
        self.assertEqual(len(paths), 8)
