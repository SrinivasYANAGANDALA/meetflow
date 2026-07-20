import unittest

from app import create_app


class AuthBlueprintTest(unittest.TestCase):
    def test_login_route_is_registered(self):
        app = create_app()

        rule = next(
            (rule for rule in app.url_map.iter_rules() if rule.endpoint == "auth.login"),
            None,
        )

        self.assertIsNotNone(rule)
        self.assertEqual(rule.rule, "/auth/login")


if __name__ == "__main__":
    unittest.main()
