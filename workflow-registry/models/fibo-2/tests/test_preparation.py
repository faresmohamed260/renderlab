"""Tests for Studio-equivalent FIBO workflow preparation without cloud calls."""
import base64
import io
import json
import unittest
from PIL import Image
from unittest.mock import Mock
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "model-infra"))
from preparation_contract import load_processor, legacy_response
processor = load_processor("fibo-2")
decode, UNET, CLIP, VAE = processor.decode, processor.UNET, processor.CLIP, processor.VAE
def prepare(data, writer=None):
    return legacy_response(processor.prepare(data, writer), data.get("format","legacy"))

def png(color, size=(128, 128), mode="RGB"):
    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()

class FiboTests(unittest.TestCase):
    def test_generation_manual(self):
        writer = Mock()
        p = prepare({"mode":"generate", "vgl_json":{"short_description":"Red cube"}}, writer)
        writer.assert_not_called()
        g = p["workflow"]
        self.assertEqual(g["1"]["inputs"]["unet_name"], UNET)
        self.assertEqual(g["2"]["inputs"]["clip_name"], CLIP)
        self.assertEqual(g["3"]["inputs"]["vae_name"], VAE)
        self.assertEqual(g["5"]["inputs"]["width"], 1024)
        self.assertEqual(g["6"]["inputs"]["steps"], 4)
        self.assertEqual(p["uploads"], [])
        self.assertEqual(p["vgl_writer"], "manual")
    def test_references_order(self):
        refs = [png("red"), png("blue"), png("green"), png("yellow")]
        p = prepare({"mode":"edit", "images":refs, "vgl_json":{"edit_instruction":"combine"}})
        self.assertEqual(len(p["uploads"]),4)
        for i, u in enumerate(p["uploads"],1):
            self.assertEqual(p["workflow"]["5"]["inputs"][f"images.image_{i}"],[f"image-{i}",0])
            self.assertEqual(p["workflow"][f"image-{i}"]["inputs"]["image"],u["file_path"])
        self.assertEqual(decode(p["uploads"][1]["data_base64"]).getpixel((0,0)),(0,0,255))
    def test_mask_matches_local_gray_fill(self):
        p = prepare({"mode":"edit","images":[png("red")],"mask":png(255,mode="L"),"vgl_json":{"edit_instruction":"change"}})
        self.assertEqual(decode(p["uploads"][0]["data_base64"]).getpixel((0,0)),(128,128,128))
    def test_negative_prompt(self):
        p = prepare({"mode":"generate","vgl_json":{"short_description":"cube"},"negative_prompt":"blur"})
        self.assertEqual(p["workflow"]["6"]["inputs"]["cfg"],2.0)
        self.assertEqual(p["workflow"]["5"]["inputs"]["negative_prompt"],"blur")
    def test_gemini_only_when_needed(self):
        writer=Mock(return_value={"json_instruction":'{"edit_instruction":"change"}',"model":"gemini/test","seconds":1.5})
        p=prepare({"mode":"edit","images":[png("red"),png("blue")],"instruction":"combine"},writer)
        self.assertEqual(p["vgl_writer"],"gemini")
        self.assertEqual(len(writer.call_args.args[0]["images"]),2)
        self.assertEqual(p["vgl_seconds"],1.5)
    def test_inspiration_not_render_reference(self):
        writer=Mock(return_value={"json_instruction":'{"short_description":"scene"}',"model":"gemini/test","seconds":1})
        p=prepare({"mode":"generate","instruction":"inspire","inspiration":png("red")},writer)
        self.assertEqual(p["uploads"],[])
        self.assertTrue(writer.call_args.args[0]["inspiration"])
    def test_reject_bad_inputs(self):
        for data in [
            {"mode":"edit","images":[],"vgl_json":{"edit_instruction":"a"}},
            {"mode":"edit","images":[png("red"),png("blue")],"mask":png(255,mode="L"),"vgl_json":{"edit_instruction":"a"}},
            {"mode":"generate","width":123,"vgl_json":{"short_description":"a"}},
            {"mode":"generate","vgl_json":{"short_description":"a"},"steps":9},
            {"mode":"generate","vgl_json":[]},
            {"mode":"generate","images":[png("red")],"vgl_json":{"short_description":"a"}},
        ]:
            with self.subTest(data=data.keys()),self.assertRaises(ValueError):
                prepare(data)
    def test_disabled_writer_fails(self):
        with self.assertRaises(RuntimeError):
            prepare({"mode":"generate","instruction":"red cube"})

if __name__=="__main__":
    unittest.main()
