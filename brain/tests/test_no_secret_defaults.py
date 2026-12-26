"""config.py is in a public repo, so no secret may have a default in it.

The TimescaleDB password was the fallback of its os.getenv for ten months, and
production ran on that fallback. This reads config.py as source, so it needs
nothing installed. Standard library only:

    cd brain && python3 -m unittest discover -s tests -v
"""

import ast
import os
import unittest

CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.py")

# A variable whose name contains one of these holds a secret.
SECRET_WORDS = ("PASSWORD", "TOKEN", "API_KEY", "SECRET")


def env_reads(source):
    """Every os.getenv(...) and os.environ.get(...) call with a literal name,
    as (name, default node or None)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        target = ast.unparse(node.func)
        if target not in ("os.getenv", "os.environ.get"):
            continue
        if not node.args or not isinstance(node.args[0], ast.Constant):
            continue
        default = node.args[1] if len(node.args) > 1 else None
        for keyword in node.keywords:
            if keyword.arg == "default":
                default = keyword.value
        found.append((node.args[0].value, default))
    return found


def secrets_with_a_default(source):
    """Names of secret variables whose default is anything but nothing or ''."""
    bad = []
    for name, default in env_reads(source):
        if not any(word in name.upper() for word in SECRET_WORDS):
            continue
        if default is None:
            continue
        if isinstance(default, ast.Constant) and default.value in ("", None):
            continue
        bad.append(name)
    return bad


class NoSecretDefaults(unittest.TestCase):
    def test_config_has_no_default_for_any_secret(self):
        with open(CONFIG) as f:
            self.assertEqual(secrets_with_a_default(f.read()), [])

    def test_config_reads_the_secrets_this_guards(self):
        # If config.py stopped using os.getenv, the test above would pass on
        # an empty list and guard nothing.
        with open(CONFIG) as f:
            names = [name for name, _ in env_reads(f.read())]
        for name in ("TIMESCALEDB_PASSWORD", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
            self.assertIn(name, names)

    def test_a_literal_default_is_caught(self):
        source = 'import os\nP = os.getenv("DB_PASSWORD", "hunter2")\n'
        self.assertEqual(secrets_with_a_default(source), ["DB_PASSWORD"])

    def test_environ_get_and_a_keyword_default_are_caught(self):
        source = (
            'import os\n'
            'A = os.environ.get("SERVICE_TOKEN", "abc")\n'
            'B = os.getenv("OTHER_API_KEY", default="abc")\n'
        )
        self.assertEqual(secrets_with_a_default(source), ["SERVICE_TOKEN", "OTHER_API_KEY"])

    def test_a_default_that_is_not_a_literal_is_caught(self):
        source = 'import os\nP = os.getenv("DB_PASSWORD", FALLBACK)\n'
        self.assertEqual(secrets_with_a_default(source), ["DB_PASSWORD"])

    def test_an_empty_default_and_no_default_are_fine(self):
        source = (
            'import os\n'
            'A = os.getenv("DB_PASSWORD", "")\n'
            'B = os.getenv("GROQ_API_KEY")\n'
            'C = os.getenv("OLLAMA_MODEL", "gemma4:12b")\n'
        )
        self.assertEqual(secrets_with_a_default(source), [])


if __name__ == "__main__":
    unittest.main()
