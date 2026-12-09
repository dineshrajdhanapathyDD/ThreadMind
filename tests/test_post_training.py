import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import post_training as pt  # noqa: E402

RUN = {"id": "r1", "best_hyperparams": {"lora_r": 16.0, "lora_alpha": 32.0,
                                        "lora_trainable_modules": "q_proj,v_proj"}}


def _write_adapter(d: Path, r: int = 16, base: str = "Qwen/Qwen3.5-4B", modules=("q_proj", "v_proj")):
    d.mkdir(parents=True, exist_ok=True)
    (d / "adapter_config.json").write_text(json.dumps({"base_model_name_or_path": base, "peft_type": "LORA", "r": r,
                                                       "lora_alpha": 32, "target_modules": list(modules)}))
    header = {"m.q_proj.lora_A.weight": {"dtype": "F32", "shape": [r, 8], "data_offsets": [0, 0]},
              "m.q_proj.lora_B.weight": {"dtype": "F32", "shape": [8, r], "data_offsets": [0, 0]}}
    raw = json.dumps(header).encode()
    (d / "adapter_model.safetensors").write_bytes(struct.pack("<Q", len(raw)) + raw)


def test_valid_adapter_passes(tmp_path):
    _write_adapter(tmp_path)
    res = pt.verify(RUN, tmp_path)
    assert res["passes_static_checks"], res["problems"]
    assert res["format"].startswith("lora_adapter")


def test_wrong_base_and_rank_fail(tmp_path):
    _write_adapter(tmp_path, r=8, base="/tmp/local/model")
    res = pt.verify(RUN, tmp_path)
    assert not res["passes_static_checks"]
    assert any("base_model_name_or_path" in p for p in res["problems"])
    assert any("r 8" in p for p in res["problems"])
