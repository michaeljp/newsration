from unittest import TestCase
from unittest.mock import patch
from newsration import app, cache, feed_service

RSS = b"""<rss version="2.0"><channel><title>Sample news</title>
<link>https://example.org</link><description>News</description>
<item><title>Sample headline</title><link>https://example.org/article</link>
<pubDate>Sat, 19 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>"""


class FeedTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = app.test_client()

    @patch("urllib.request.urlopen")
    def test_cache_and_render(self, fetch):
        fetch.return_value.__enter__.return_value.read.return_value = RSS
        for _ in range(2):
            self.assertIn(b"Sample headline", self.client.get("/bbc").data)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.kwargs["timeout"], 8)

    @patch("newsration.feed_service.get_feed_from_url")
    def test_partial_outage(self, get):
        def fetch(url):
            if "bbci" in url:
                raise TimeoutError
            return feed_service.atoma.parse_rss_bytes(RSS)
        get.side_effect = fetch
        result = self.client.get("/")
        self.assertEqual(result.status_code, 200)
        self.assertIn(b"Sample headline", result.data)
        self.assertEqual(self.client.get("/bbc").status_code, 503)

    @patch("urllib.request.urlopen")
    def test_oversize(self, fetch):
        fetch.return_value.__enter__.return_value.read.return_value = bytes(5242881)
        self.assertEqual(self.client.get("/bbc").status_code, 503)

    @patch("urllib.request.urlopen", side_effect=TimeoutError)
    def test_all_offline(self, fetch):
        self.assertEqual(self.client.get("/").status_code, 503)
