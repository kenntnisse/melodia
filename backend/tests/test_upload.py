"""
Tests for the /api/upload handler's error paths.

Run from the backend directory:
    python -m unittest tests.test_upload -v
"""
import asyncio
import glob
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import HTTPException  # noqa: E402
from app import main  # noqa: E402


class FakeUpload:
    """Minimal stand-in for fastapi UploadFile."""

    def __init__(self, filename, content=b"", read_error=None):
        self.filename = filename
        self._content = content
        self._read_error = read_error

    async def read(self):
        if self._read_error is not None:
            raise self._read_error
        return self._content


def leftover_upload_files():
    return set(glob.glob("/tmp/upload_*.mid"))


class UploadErrorPathTests(unittest.TestCase):

    def setUp(self):
        self.before = leftover_upload_files()

    def tearDown(self):
        # Any file created by these tests must not be left behind
        for path in leftover_upload_files() - self.before:
            os.remove(path)

    def run_upload(self, upload):
        return asyncio.run(main.upload_midi(upload))

    def test_wrong_extension_returns_400(self):
        with self.assertRaises(HTTPException) as cm:
            self.run_upload(FakeUpload("song.wav", b"data"))
        self.assertEqual(cm.exception.status_code, 400)

    def test_read_failure_returns_500_not_name_error(self):
        # Failure before temp_path is assigned: the finally block must not NameError
        upload = FakeUpload("song.mid", read_error=OSError("disk gone"))
        with self.assertRaises(HTTPException) as cm:
            self.run_upload(upload)
        self.assertEqual(cm.exception.status_code, 500)
        self.assertIn("Processing error", cm.exception.detail)
        self.assertNotIn("NameError", cm.exception.detail)

    def test_invalid_midi_returns_500_and_cleans_temp_file(self):
        upload = FakeUpload("song.mid", content=b"not a midi file")
        with self.assertRaises(HTTPException) as cm:
            self.run_upload(upload)
        self.assertEqual(cm.exception.status_code, 500)
        self.assertEqual(leftover_upload_files() - self.before, set())

    def test_no_notes_returns_400_and_cleans_temp_file(self):
        import mido
        mid = mido.MidiFile()
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.MetaMessage("end_of_track", time=0))
        import io
        buf = io.BytesIO()
        mid.save(file=buf)

        upload = FakeUpload("empty.mid", content=buf.getvalue())
        with self.assertRaises(HTTPException) as cm:
            self.run_upload(upload)
        self.assertEqual(cm.exception.status_code, 400)
        self.assertEqual(leftover_upload_files() - self.before, set())

    def test_successful_upload_saves_and_cleans_temp_file(self):
        import io
        import mido
        mid = mido.MidiFile()
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.Message("note_on", note=60, velocity=64, time=0))
        track.append(mido.Message("note_off", note=60, velocity=0, time=480))
        buf = io.BytesIO()
        mid.save(file=buf)

        fake_db = mock.MagicMock()
        fake_db.flush.side_effect = lambda: setattr(
            fake_db.add.call_args_list[0].args[0], "id", "song-123"
        )
        with mock.patch.object(main, "SessionLocal", return_value=fake_db):
            result = self.run_upload(FakeUpload("tune.mid", content=buf.getvalue()))

        self.assertEqual(result["message"], "Song uploaded successfully")
        fake_db.commit.assert_called_once()
        self.assertEqual(leftover_upload_files() - self.before, set())


if __name__ == "__main__":
    unittest.main()
