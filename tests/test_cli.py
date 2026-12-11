import unittest
import io
from contextlib import redirect_stdout
from drafnir.cli import parse_github_repo_url, discover, parse_skill_md, main

class ModeTests(unittest.TestCase):
 def test_bare_cli_defaults_to_json_ai_mode(self):
  output=io.StringIO()
  with redirect_stdout(output): code=main([])
  import json
  result=json.loads(output.getvalue())
  self.assertEqual(code,0);self.assertTrue(result["ok"]);self.assertEqual(result["command"],"help")
 def test_manual_flag_selects_human_help(self):
  output=io.StringIO()
  with redirect_stdout(output): code=main(["--manual"])
  self.assertEqual(code,0);self.assertIn("AI mode (default)",output.getvalue());self.assertFalse(output.getvalue().lstrip().startswith("{"))

class ValidationTests(unittest.TestCase):
 def test_urls(self):
  for suffix in ("", "/", ".git"):
   parsed,err=parse_github_repo_url("https://github.com/Heighxomium/skills-for-all"+suffix)
   self.assertIsNone(err); self.assertEqual(parsed[2],"https://github.com/Heighxomium/skills-for-all")
  cases={"Heighxomium/skills-for-all":"repo name","git@github.com:Heighxomium/skills-for-all.git":"SSH","https://github.com/owner/repo/tree/main":"folder link","https://gitlab.com/owner/repo":"different site","https://github.com/owner":"profile","":"Paste"}
  for value, phrase in cases.items():
   with self.subTest(value=value):self.assertIn(phrase,parse_github_repo_url(value)[1])
 def test_frontmatter(self):
  self.assertEqual(parse_skill_md("---\nname: other\ndescription: useful\n---\nBody"),{"frontmatter_name":"other","description":"useful"})

class DiscoveryTests(unittest.TestCase):
 def test_names_duplicates_and_root(self):
  tree=[{"type":"blob","path":"data/resources/python-skill/SKILL.md"},{"type":"blob","path":"other/python-skill/SKILL.md"},{"type":"blob","path":"SKILL.md"},{"type":"blob","path":"data/resources/SKILL.md"}]
  result=discover(tree,"repo")
  self.assertEqual([x["skill"] for x in result],["repo","python-skill","python-skill__2"])
  self.assertEqual(result[1]["source_path"],"data/resources/python-skill/SKILL.md")

if __name__=="__main__":unittest.main()
