import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode, urlparse

from dotenv import dotenv_values
from openai import OpenAI, OpenAIError
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
DOWNLOAD_DIR = Path("downloads")
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}


class MusicAgentError(Exception):
    pass


@dataclass(frozen=True)
class Recommendation:
    title: str
    artist: str
    reason: str

    @property
    def youtube_search_url(self) -> str:
        query = urlencode({"search_query": f"{self.artist} {self.title}"})
        return f"https://www.youtube.com/results?{query}"


def parse_recommendations(content: str | None) -> list[Recommendation]:
    try:
        data = json.loads(content or "")
    except json.JSONDecodeError as error:
        raise MusicAgentError("The model returned invalid recommendation data.") from error

    items = data.get("recommendations") if isinstance(data, dict) else None
    if not isinstance(items, list) or len(items) != 3:
        raise MusicAgentError("The model did not return exactly three recommendations.")

    recommendations = []
    for item in items:
        if not isinstance(item, dict):
            raise MusicAgentError("A recommendation was missing required details.")
        title, artist, reason = (
            item.get("title"),
            item.get("artist"),
            item.get("reason"),
        )
        if not all(isinstance(value, str) and value.strip() for value in (title, artist, reason)):
            raise MusicAgentError("A recommendation was missing required details.")
        recommendations.append(
            Recommendation(title=title.strip(), artist=artist.strip(), reason=reason.strip())
        )
    return recommendations


def recommend_songs(client: OpenAI, preferences: str) -> list[Recommendation]:
    response = client.chat.completions.create(
        model=MODEL,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a thoughtful music recommender. Recommend exactly three real "
                    "songs that fit the user's preferences. Return only a JSON object with "
                    'a "recommendations" array; each item must contain string fields '
                    '"title", "artist", and "reason".'
                ),
            },
            {"role": "user", "content": preferences},
        ],
    )
    return parse_recommendations(response.choices[0].message.content)


def is_youtube_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme in {"http", "https"}
        and parsed.hostname is not None
        and parsed.hostname.lower() in YOUTUBE_HOSTS
        and parsed.username is None
        and parsed.password is None
    )


def is_creative_commons_license(license_name: object) -> bool:
    return isinstance(license_name, str) and "creative commons" in license_name.lower()


def load_api_key(env_file: Path | None) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key or env_file is None:
        return api_key
    if not env_file.is_file():
        raise MusicAgentError(f"Environment file not found: {env_file}")
    try:
        return dotenv_values(env_file).get("OPENAI_API_KEY")
    except OSError as error:
        raise MusicAgentError(f"Could not read environment file: {env_file}") from error


def download_creative_commons_video(url: str, download_dir: Path) -> None:
    if not is_youtube_url(url):
        raise MusicAgentError("Please enter a video URL from youtube.com or youtu.be.")

    with YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
        info = ydl.extract_info(url, download=False)

    if not is_creative_commons_license(info.get("license")):
        raise MusicAgentError(
            "This video is not identified as Creative Commons-licensed, so it was not downloaded."
        )

    print(f"\nFound: {info.get('title', 'Untitled')} — {info['license']}")
    if input("Download this licensed video as audio? [y/N]: ").strip().lower() not in {
        "y",
        "yes",
    }:
        print("Download cancelled.")
        return

    download_dir.expanduser().mkdir(parents=True, exist_ok=True)
    options = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "outtmpl": str(download_dir.expanduser() / "%(title)s.%(ext)s"),
    }
    with YoutubeDL(options) as ydl:
        ydl.download([url])
    print(f"Saved to {download_dir.expanduser()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recommend songs based on your preferences.")
    parser.add_argument(
        "--env-file",
        type=Path,
        help="Optional .env file to read OPENAI_API_KEY from if it is not already set.",
    )
    args = parser.parse_args(argv)

    try:
        api_key = load_api_key(args.env_file)
    except MusicAgentError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    if not api_key:
        print("Set OPENAI_API_KEY before starting the music agent.", file=sys.stderr)
        return 1

    preferences = input("What music do you like? Include genres, artists, or a mood: ").strip()
    if not preferences:
        print("Please enter at least one music preference.", file=sys.stderr)
        return 1

    try:
        recommendations = recommend_songs(OpenAI(api_key=api_key), preferences)
        print("\nHere are three recommendations:")
        for index, recommendation in enumerate(recommendations, start=1):
            print(f"\n{index}. {recommendation.title} — {recommendation.artist}")
            print(f"   Why: {recommendation.reason}")
            print(f"   Listen: {recommendation.youtube_search_url}")

        if input(
            "\nWant to download one? Only Creative Commons-licensed videos can be downloaded. [y/N]: "
        ).strip().lower() not in {"y", "yes"}:
            return 0

        selection = input("Recommendation number (1-3): ").strip()
        if selection not in {"1", "2", "3"}:
            print("Choose a recommendation number from 1 to 3.", file=sys.stderr)
            return 1

        selected = recommendations[int(selection) - 1]
        print(f"Selected: {selected.title} — {selected.artist}")
        print(f"Search: {selected.youtube_search_url}")
        video_url = input(
            "Paste its YouTube video URL (choose a Creative Commons-licensed upload): "
        ).strip()
        download_path = input(f"Download folder [{DOWNLOAD_DIR}]: ").strip()
        download_dir = Path(download_path) if download_path else DOWNLOAD_DIR
        download_creative_commons_video(video_url, download_dir)
    except (MusicAgentError, OpenAIError, DownloadError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
