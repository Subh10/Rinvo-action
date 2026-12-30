import os
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from action.client import synthesize


WAV = b"RIFF" + (b"\x00" * 4) + b"WAVE" + b"fmt "


class FakeResponse:
    status = 200

    def __init__(self, body=WAV, content_type="audio/wav"):
        self.body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class ClientTests(unittest.TestCase):
    def test_saves_wav_and_sets_github_output(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "speech.wav"
            output = Path(directory) / "github-output"
            with patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}):
                with patch("action.client.urlopen", return_value=FakeResponse()) as request:
                    result = synthesize(
                        "https://tts.example.com", "Hello Rinvo", str(target), "secret"
                    )
            self.assertEqual(result, target)
            self.assertEqual(target.read_bytes(), WAV)
            self.assertIn(f"audio_path={target.as_posix()}", output.read_text())
            sent = request.call_args.args[0]
            self.assertEqual(sent.full_url, "https://tts.example.com/v1/audio/speech")
            self.assertEqual(sent.get_header("Authorization"), "Bearer secret")

    def test_rejects_empty_text(self):
        with self.assertRaisesRegex(ValueError, "text must not be empty"):
            synthesize("https://tts.example.com", " ", "out.wav")

    def test_rejects_non_http_url(self):
        with self.assertRaisesRegex(ValueError, "absolute HTTP"):
            synthesize("file:///tmp/api", "hello", "out.wav")

    def test_rejects_invalid_wav(self):
        with patch("action.client.urlopen", return_value=FakeResponse(body=b"not-a-wav")):
            with self.assertRaisesRegex(RuntimeError, "not a valid RIFF/WAVE"):
                synthesize("https://tts.example.com", "hello", "out.wav")


if __name__ == "__main__":
    unittest.main()
