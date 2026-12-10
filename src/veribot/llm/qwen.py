"""Qwen2.5-3B-Instruct through Hugging Face Transformers (the institutional adapter).

* Lazy: importing this module never imports torch/transformers or downloads weights.
* One inference proposes intent and entities as JSON; the separate validators in veribot.nlp
  check each part. The model never receives a database handle - only a short context summary.
* Unavailable / timeout / load errors become ModelUnavailable; the orchestrator then refuses to
  interpret natural language and points to the structured forms (nothing is executed).
* Not exercised in the build sandbox (no GPU, model hub unreachable): see evidence E-MODEL-01.
"""
from __future__ import annotations

import json
import threading

from veribot.llm.base import ModelUnavailable
from veribot.nlp.prompt import build_messages


class QwenAdapter:
    name = "qwen"
    simulated = False

    def __init__(self, model_id: str = "Qwen/Qwen2.5-3B-Instruct", max_new_tokens: int = 220,
                 max_time_s: float = 45.0, hf_token: str | None = None):
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self.max_time_s = max_time_s
        self.hf_token = hf_token
        self._tok = None
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            try:
                import torch
                from transformers import AutoModelForCausalLM, AutoTokenizer
                if not torch.cuda.is_available():
                    raise ModelUnavailable("no CUDA GPU is visible to PyTorch")
                kw = {"token": self.hf_token} if self.hf_token else {}
                self._tok = AutoTokenizer.from_pretrained(self.model_id, **kw)
                self._model = AutoModelForCausalLM.from_pretrained(
                    self.model_id, torch_dtype=torch.float16, device_map="auto", **kw)
                self._model.eval()
            except ModelUnavailable:
                raise
            except Exception as exc:                                    # noqa: BLE001
                raise ModelUnavailable(f"Qwen could not be loaded ({type(exc).__name__})") from exc

    def is_available(self) -> bool:
        try:
            self._load()
            return True
        except ModelUnavailable:
            return False

    def propose(self, message: str, context_summary: dict) -> str:
        self._load()
        import torch
        try:
            text = self._tok.apply_chat_template(build_messages(message, context_summary),
                                                 tokenize=False, add_generation_prompt=True)
            inputs = self._tok([text], return_tensors="pt").to(self._model.device)
            with torch.no_grad():
                out = self._model.generate(**inputs, max_new_tokens=self.max_new_tokens, do_sample=False,
                                           max_time=self.max_time_s, pad_token_id=self._tok.eos_token_id)
            gen = out[0][inputs["input_ids"].shape[1]:]
            return self._tok.decode(gen, skip_special_tokens=True)
        except Exception as exc:                                        # noqa: BLE001
            raise ModelUnavailable(f"Qwen inference failed ({type(exc).__name__})") from exc


def describe() -> str:
    return json.dumps({"adapter": "qwen", "library": "transformers", "device_policy": "GPU (A40) for Qwen only"})
