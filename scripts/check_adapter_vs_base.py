"""Check adapter tensor shapes and the archived config against the public Qwen/Qwen3.5-4B config (read-only).

The adapter's adapter_config.json names `togethercomputer/Qwen3.5-4B` (the training provider's copy, not
publicly readable). Weight identity with Qwen/Qwen3.5-4B cannot be proven from here; this script checks
architecture compatibility only. Writes reports/adapter_base_compat.json.
"""
from __future__ import annotations

import json
import re
import struct
import sys
import urllib.request
from collections import Counter

from _common import ROOT, show

from threadmind.adaption_workflow import now

RUN = "dc3d7dda-b817-4464-b462-9a21514cf09d"
D = ROOT / "models/checkpoints" / RUN
REV = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"


def header(p):
    with p.open("rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        return {k: v for k, v in json.loads(fh.read(n)).items() if k != "__metadata__"}


def main() -> int:
    url = f"https://huggingface.co/Qwen/Qwen3.5-4B/resolve/{REV}/config.json"
    pub = json.loads(urllib.request.urlopen(url, timeout=30).read())
    arc = json.loads((D / "config.json").read_text(encoding="utf-8"))
    pt, at = pub.get("text_config", pub), arc.get("text_config", arc)
    keys = sorted(set(pt) | set(at))
    # Non-structural keys: dtype naming, cache flag (training sets use_cache=false), and partial_rotary_factor,
    # which the public config stores inside rope_parameters.
    ignore = {"torch_dtype", "dtype", "use_cache"}
    if at.get("partial_rotary_factor") == (pt.get("rope_parameters") or {}).get("partial_rotary_factor"):
        ignore.add("partial_rotary_factor")
    diff = {k: {"public": pt.get(k), "archive": at.get(k)} for k in keys if pt.get(k) != at.get(k) and k not in ignore}
    ignored = sorted(k for k in ignore if pt.get(k) != at.get(k))
    top_diff = {k: {"public": pub.get(k), "archive": arc.get(k)} for k in ("architectures", "model_type")
                if pub.get(k) != arc.get(k)}
    h = header(D / "adapter_model.safetensors")
    H = pt["hidden_size"]
    inter = pt.get("intermediate_size")
    nh, nkv, hd = pt.get("num_attention_heads"), pt.get("num_key_value_heads"), pt.get("head_dim")
    full_layers = [i for i, t in enumerate(pt.get("layer_types", [])) if t == "full_attention"]
    per_layer = Counter()
    shape_problems = []
    for k, v in h.items():
        m = re.search(r"layers\.(\d+)\.(self_attn|mlp|linear_attn)\.(\w+)\.lora_([AB])", k)
        if not m:
            shape_problems.append(f"unexpected tensor name {k}")
            continue
        layer, block, mod, ab = int(m.group(1)), m.group(2), m.group(3), m.group(4)
        per_layer[(block, mod)] += 1
        shp = v["shape"]
        if block == "self_attn" and layer not in full_layers:
            shape_problems.append(f"{k}: attention adapter on a non-full-attention layer")
        if ab == "A":
            in_dim = {"q_proj": H, "k_proj": H, "v_proj": H, "o_proj": nh * hd if nh and hd else None,
                      "gate_proj": H, "up_proj": H, "down_proj": inter}.get(mod)
            if in_dim and shp[1] != in_dim:
                shape_problems.append(f"{k}: in_features {shp[1]} != expected {in_dim}")
    out = {"checked_at": now(), "public_config_url": url,
           "adapter_declares_base": json.loads((D / "adapter_config.json").read_text())["base_model_name_or_path"],
           "text_config_differences": diff, "ignored_non_structural_differences": ignored, "top_level_differences": top_diff,
           "full_attention_layers": full_layers, "lora_tensors_per_block_module": {f"{a}.{b}": n for (a, b), n in sorted(per_layer.items())},
           "shape_problems": shape_problems[:20]}
    out["architecture_compatible"] = not diff and not top_diff and not shape_problems
    out["weights_identity_verified"] = False
    out["note"] = ("togethercomputer/Qwen3.5-4B returned HTTP 401 (not public). Architecture matches if the flag above is "
                   "true; that the provider's weights equal Qwen/Qwen3.5-4B is an assumption until the adapter is shown to "
                   "load and improve the base model in the smoke stage.")
    (ROOT / "reports/adapter_base_compat.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("adapter vs public base", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
