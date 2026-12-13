# YouTube Music Recommender

A small command-line agent that recommends songs based on your preferences and provides YouTube search links. It can download audio only from videos identified as Creative Commons-licensed, and asks for confirmation before downloading.

## Setup

Requires Python 3.10 or newer and an OpenAI API key.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENAI_API_KEY="your-api-key"
python music_agent.py
```

Alternatively, read `OPENAI_API_KEY` from a local `.env` file without copying it into this repository:

```bash
python music_agent.py --env-file "$HOME/path/to/.env"
```

The model defaults to `gpt-4o-mini`; set `OPENAI_MODEL` to use another compatible model. Downloads go to `downloads/` by default.

## Tests

```bash
python -m unittest -v test_music_agent.py
```
