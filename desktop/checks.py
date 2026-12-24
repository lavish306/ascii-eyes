"""Windows tests run separately from the web project's pytest suite."""
from pathlib import Path
import tempfile
import unittest
import wave
from unittest.mock import patch

from backend.app.config import Problem
from backend.app.media import ROOT, tool
from desktop.worker import export_file, soundtrack


class Files(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)

    def test_export_preserves_existing_files(self):
        original=self.path/"original.png"
        original.write_bytes(b"original")
        result=self.path/"render.png"
        result.write_bytes(b"result")
        with self.assertRaises(FileExistsError):
            export_file(result,original)
        with self.assertRaises(ValueError):
            export_file(result,self.path/"different.mp4")
        destination=self.path/"portrait 01.png"
        export_file(result,destination)
        self.assertEqual(destination.read_bytes(),result.read_bytes())
        self.assertEqual(original.read_bytes(),b"original")

    def test_no_path_fallback_in_bundle(self):
        with patch("sys.frozen",True,create=True),patch("backend.app.media.ROOT",self.path):
            with self.assertRaises(Problem):
                tool("ffmpeg")

    def test_local_audio(self):
        ffmpeg=ROOT/"runtime/desktop-assets/runtime/ffmpeg.exe"
        for seconds in [1,16]:
            source=self.path/f"{seconds}.wav"
            with wave.open(str(source),"wb") as wav:
                wav.setparams((1,2,22050,0,"NONE",""))
                wav.writeframes(bytes(22050*seconds*2))
            target=self.path/f"{seconds}-converted.wav"
            if seconds==1:
                with self.assertRaisesRegex(Problem,"15 seconds"):
                    soundtrack(source,target,ffmpeg)
            else:
                soundtrack(source,target,ffmpeg)
                with wave.open(str(target)) as wav:
                    self.assertEqual((wav.getnframes(),wav.getnchannels()),(44100*15,2))

    def test_both_guide_photos(self):
        from backend.app.ingest import load
        from backend.app.detection import detect
        for n,method in enumerate(("face","cascade")):
            source=load(ROOT/f"frontend/public/guide-{n}.jpg")
            with patch("backend.app.detection.MODEL",ROOT/"runtime/desktop-assets/runtime/models/face_landmarker.task"):
                pair=detect(source)
            self.assertEqual(pair.method,method)
            self.assertEqual(len(pair.eyes),2)


if __name__=="__main__":
    unittest.main()
