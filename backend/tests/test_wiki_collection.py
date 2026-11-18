from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("wiki_collector", Path(__file__).resolve().parents[2] / "tools" / "collect_wiki_knowledge.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class WikiCollectionTest(unittest.TestCase):
    def test_uses_article_body_not_a_small_parser_fragment_and_preserves_table_cells(self):
        html = self.sample('<table><tr><td>input</td><td>output</td></tr></table><p>' + '본문 문장 ' * 30 + '</p>')
        html = html.replace('<body>', '<body><div class="mw-parser-output"><p>small fragment</p></div>')
        result = collector.extract(html)
        self.assertNotIn('small fragment', str(result['sections']))
        self.assertIn('input output', str(result['sections']))

    def sample(self, body: str) -> str:
        return ('<html><head><link rel="canonical" href="https://minecraft.wiki/w/Test">'
                '<link rel="license" href="https://creativecommons.org/licenses/by-nc-sa/3.0/">'
                '</head><body><script>var config={"wgRevisionId":123};</script>'
                '<h1 id="firstHeading">Test</h1><div class="mw-parser-output">' + body + '</div></body></html>')

    def test_extracts_article_with_revision_and_excludes_navigation_scripts_and_images(self):
        result = collector.extract(self.sample('<h2>Mechanics</h2><p>' + '관측한 부품의 방향을 확인한다. ' * 10
                                              + '</p><div class="navbox"><p>navigation</p></div>'
                                              '<script>malicious()</script><figure>image caption</figure>'))
        self.assertEqual(123, result['revision'])
        self.assertEqual('Mechanics', result['sections'][0]['heading'])
        text = str(result['sections'])
        for excluded in ('navigation', 'malicious', 'image caption'):
            self.assertNotIn(excluded, text)

    def test_rejects_challenge_and_unlicensed_or_external_article(self):
        valid = self.sample('<p>' + 'actual article text ' * 15 + '</p>')
        for html in ('<html>Just a moment</html>', valid.replace('by-nc-sa/3.0', 'by/4.0'),
                     valid.replace('https://minecraft.wiki/w/Test', 'https://example.com/Test')):
            with self.subTest(html=html[:50]), self.assertRaises(ValueError):
                collector.extract(html)

    def test_robots_wildcards_block_api_history_and_private_namespaces(self):
        robots = 'User-agent: *\nDisallow: /*api.php\nDisallow: /*?action=\nDisallow: /w/User:\nUser-agent: GPTBot\nDisallow: /'
        for path in ('/api.php?action=query', '/w/Test?action=history', '/w/User:Example'):
            self.assertFalse(collector.allowed(robots, path))
        self.assertTrue(collector.allowed(robots, '/w/Nether'))

    def test_client_specific_denial_and_allow_exception_are_respected(self):
        self.assertFalse(collector.allowed('User-agent: *\nAllow: /\nUser-agent: MineAssistResearch\nDisallow: /', '/w/Test'))
        robots = 'User-agent: *\nDisallow: /w/\nAllow: /w/Nether$'
        self.assertTrue(collector.allowed(robots, '/w/Nether'))
        self.assertFalse(collector.allowed(robots, '/w/Nether/Other'))


if __name__ == '__main__':
    unittest.main()
