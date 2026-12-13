import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from music_agent import (
    MusicAgentError,
    Recommendation,
    download_creative_commons_video,
    is_creative_commons_license,
    is_youtube_url,
    load_api_key,
    parse_recommendations,
)


class MusicAgentTests(unittest.TestCase):
    def test_builds_youtube_search_link(self):
        recommendation = Recommendation("Rush", "Ayra Starr", "Afropop energy")
        self.assertEqual(
            recommendation.youtube_search_url,
            "https://www.youtube.com/results?search_query=Ayra+Starr+Rush",
        )

    def test_accepts_exactly_three_recommendations(self):
        content = (
            '{"recommendations": ['
            '{"title":"One","artist":"A","reason":"Fits"},'
            '{"title":"Two","artist":"B","reason":"Fits"},'
            '{"title":"Three","artist":"C","reason":"Fits"}]}'
        )
        self.assertEqual(len(parse_recommendations(content)), 3)

    def test_rejects_malformed_recommendations(self):
        with self.assertRaises(MusicAgentError):
            parse_recommendations('{"recommendations": []}')

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    def test_reads_api_key_from_selected_env_file(self):
        with TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / ".env"
            env_file.write_text("OPENAI_API_KEY=test-key\nGEMINI_API_KEY=unused\n")
            self.assertEqual(load_api_key(env_file), "test-key")

    def test_only_accepts_creative_commons_license(self):
        self.assertTrue(
            is_creative_commons_license("Creative Commons Attribution license (reuse allowed)")
        )
        self.assertFalse(is_creative_commons_license("Standard YouTube License"))
        self.assertFalse(is_creative_commons_license(None))

    def test_only_accepts_youtube_video_hosts(self):
        self.assertTrue(is_youtube_url("https://youtu.be/abc123"))
        self.assertTrue(is_youtube_url("https://www.youtube.com/watch?v=abc123"))
        self.assertFalse(is_youtube_url("https://youtube.com.example.org/watch?v=abc123"))
        self.assertFalse(is_youtube_url("https://example.org/video"))

    @patch("music_agent.YoutubeDL")
    def test_does_not_download_standard_license_videos(self, youtube_dl):
        ydl = MagicMock()
        ydl.__enter__.return_value = ydl
        ydl.extract_info.return_value = {
            "title": "A song",
            "license": "Standard YouTube License",
        }
        youtube_dl.return_value = ydl

        with self.assertRaises(MusicAgentError):
            download_creative_commons_video("https://youtu.be/abc123", Path("downloads"))

        ydl.download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
