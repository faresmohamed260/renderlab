import unittest
from pathlib import Path
from unittest.mock import patch
from core import build_case, models_for_cases, lite_copies

ROOT=Path(__file__).resolve().parents[1]

class VariantLabTests(unittest.TestCase):
    def test_exact_full_lite_bindings(self):
        base={"id":"variant-case","app":"fibo-generate","values":{"vgl":"test","width":512,"height":512}}
        for variant,denoiser,encoder in [
            ("full","fibo2_edit_turbo_bf16.safetensors","qwen3vl_4b_bf16.safetensors"),
            ("lite","fibo2_edit_turbo_int8_convrot.safetensors","qwen3vl_4b_int8_convrot.safetensors")]:
            case={**base,"variant":variant}
            _,g,_=build_case(ROOT/"apps",case,lambda *args:None)
            self.assertEqual(g["1"]["inputs"]["unet_name"],denoiser)
            self.assertEqual(g["2"]["inputs"]["clip_name"],encoder)
            self.assertEqual({Path(m["file"]).name for m in models_for_cases([case],ROOT/"apps")},{denoiser,encoder,"flux2-vae.safetensors"})
    def test_lite_missing_map_fails_closed(self):
        with patch("core.lite_names",return_value={}):
            with self.assertRaisesRegex(ValueError,"No reviewed lite"):
                build_case(ROOT/"apps",{"id":"variant-case","app":"fibo-generate","variant":"lite","values":{"vgl":"test"}},lambda *args:None)
