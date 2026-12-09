"""Content-level comparison of the archive tokenizer and chat template with public Qwen/Qwen3.5-4B (read-only).

Writes reports/adapter_tokenizer_vs_public_base.json.
"""
from __future__ import annotations

import difflib
import json
import sys
import urllib.request

from _common import ROOT, show

from threadmind.adaption_workflow import now

D = ROOT / "models/checkpoints/dc3d7dda-b817-4464-b462-9a21514cf09d"
BASE = "https://huggingface.co/Qwen/Qwen3.5-4B/resolve/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/"


def get(name: str) -> bytes:
    return urllib.request.urlopen(BASE + name, timeout=120).read()


def main() -> int:
    pub_tok, loc_tok = json.loads(get("tokenizer.json")), json.loads((D / "tokenizer.json").read_text(encoding="utf-8"))
    pm, lm = pub_tok.get("model", {}), loc_tok.get("model", {})
    pub_added = {(t["id"], t["content"]) for t in pub_tok.get("added_tokens", [])}
    loc_added = {(t["id"], t["content"]) for t in loc_tok.get("added_tokens", [])}
    merges_same = [tuple(m) if isinstance(m, list) else tuple(m.split(" ")) for m in pm.get("merges", [])] == \
                  [tuple(m) if isinstance(m, list) else tuple(m.split(" ")) for m in lm.get("merges", [])]
    tok = {"model_type": [pm.get("type"), lm.get("type")], "vocab_identical": pm.get("vocab") == lm.get("vocab"),
           "vocab_size": [len(pm.get("vocab", {})), len(lm.get("vocab", {}))], "merges_identical": merges_same,
           "merges_count": [len(pm.get("merges", [])), len(lm.get("merges", []))],
           "added_tokens_identical": pub_added == loc_added,
           "added_only_in_archive": sorted(loc_added - pub_added)[:10], "added_only_in_public": sorted(pub_added - loc_added)[:10],
           "pre_tokenizer_identical": pub_tok.get("pre_tokenizer") == loc_tok.get("pre_tokenizer"),
           "normalizer_identical": pub_tok.get("normalizer") == loc_tok.get("normalizer"),
           "decoder_identical": pub_tok.get("decoder") == loc_tok.get("decoder")}
    pub_cfg = json.loads(get("tokenizer_config.json"))
    loc_cfg = json.loads((D / "tokenizer_config.json").read_text(encoding="utf-8"))
    pub_tpl = pub_cfg.get("chat_template") or get("chat_template.jinja").decode("utf-8")
    loc_tpl = (D / "chat_template.jinja").read_text(encoding="utf-8")
    diff = list(difflib.unified_diff(pub_tpl.splitlines(), loc_tpl.splitlines(), "public", "archive", lineterm="", n=1))
    cfg_keys = {k: [pub_cfg.get(k), loc_cfg.get(k)] for k in ("eos_token", "pad_token", "bos_token", "model_max_length")
                if pub_cfg.get(k) != loc_cfg.get(k)}
    out = {"checked_at": now(), "tokenizer": tok, "tokenizer_config_differences": cfg_keys,
           "chat_template_identical": pub_tpl.strip() == loc_tpl.strip(), "chat_template_diff": diff[:60]}
    out["tokenization_equivalent"] = all(tok[k] for k in ("vocab_identical", "merges_identical", "added_tokens_identical",
                                                          "pre_tokenizer_identical", "normalizer_identical"))
    (ROOT / "reports/adapter_tokenizer_vs_public_base.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    show("tokenizer / template comparison", {k: v for k, v in out.items() if k != "chat_template_diff"})
    print("\n".join(diff[:60]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
