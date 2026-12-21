"""Load mô hình 4-bit Qwen, Fine-tuning QLoRA (Assistant-only loss) và hàm suy luận ask_ai."""

from __future__ import annotations

import gc
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import torch
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    Trainer,
    TrainingArguments,
)

from . import data_xoai01, guardrails


def get_compute_dtype() -> tuple[bool, torch.dtype]:
    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    return use_bf16, (torch.bfloat16 if use_bf16 else torch.float16)


class AssistantOnlyChatDataset(torch.utils.data.Dataset):
    """Tokenize hội thoại chuẩn chat template và chỉ tính loss trên lượt trả lời của assistant."""

    @staticmethod
    def _to_ids(out: Any) -> list[int]:
        if isinstance(out, list):
            return out[0] if (out and isinstance(out[0], list)) else out
        if hasattr(out, "input_ids"):
            ids = out.input_ids
            return ids[0] if (ids and isinstance(ids[0], list)) else list(ids)
        if isinstance(out, dict) and "input_ids" in out:
            ids = out["input_ids"]
            return ids[0] if (ids and isinstance(ids[0], list)) else list(ids)
        return list(out)

    def __init__(self, samples: list[dict], tokenizer, max_length: int = 1536):
        self.records = []
        for sample in samples:
            msgs = sample["messages"]
            input_ids: list[int] = []
            labels: list[int] = []

            for i, msg in enumerate(msgs):
                prefix_msgs = msgs[:i]
                curr_msgs = msgs[: i + 1]

                prefix_ids = (
                    self._to_ids(tokenizer.apply_chat_template(prefix_msgs, tokenize=True, add_generation_prompt=False))
                    if prefix_msgs
                    else []
                )
                curr_ids = self._to_ids(
                    tokenizer.apply_chat_template(curr_msgs, tokenize=True, add_generation_prompt=False)
                )
                delta_ids = curr_ids[len(prefix_ids):]

                if msg["role"] == "assistant":
                    prompt_with_header = self._to_ids(
                        tokenizer.apply_chat_template(prefix_msgs, tokenize=True, add_generation_prompt=True)
                    )
                    header_len = max(0, len(prompt_with_header) - len(prefix_ids))
                    delta_labels = [-100] * min(header_len, len(delta_ids)) + delta_ids[header_len:]
                else:
                    delta_labels = [-100] * len(delta_ids)

                input_ids.extend(delta_ids)
                labels.extend(delta_labels)

            input_ids = input_ids[:max_length]
            labels = labels[:max_length]
            self.records.append({
                "input_ids": input_ids,
                "attention_mask": [1] * len(input_ids),
                "labels": labels,
            })

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int) -> dict:
        return self.records[idx]


def make_collator(pad_token_id: int):
    def collate_chat_batch(features: list[dict]) -> dict[str, torch.Tensor]:
        max_len = max(len(f["input_ids"]) for f in features)
        batch_input_ids, batch_attention, batch_labels = [], [], []
        for f in features:
            pad_len = max_len - len(f["input_ids"])
            batch_input_ids.append(f["input_ids"] + [pad_token_id] * pad_len)
            batch_attention.append(f["attention_mask"] + [0] * pad_len)
            batch_labels.append(f["labels"] + [-100] * pad_len)
        return {
            "input_ids": torch.tensor(batch_input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(batch_attention, dtype=torch.long),
            "labels": torch.tensor(batch_labels, dtype=torch.long),
        }

    return collate_chat_batch


def has_saved_adapter(adapter_dir: str | Path) -> bool:
    """Kiểm tra thư mục đã có adapter LoRA hợp lệ được lưu trước đó chưa."""
    path = Path(adapter_dir)
    return (path / "adapter_config.json").is_file() and (
        (path / "adapter_model.safetensors").is_file() or (path / "adapter_model.bin").is_file()
    )


class ReviewModelEngine:
    """Giữ model + tokenizer trên GPU để có thể hot-reload guardrails & Gradio mà không load lại model."""

    def __init__(self, model_name: str = "Qwen/Qwen2.5-7B-Instruct"):
        self.model_name = model_name
        self.use_bf16, self.compute_dtype = get_compute_dtype()
        self.is_finetuned = False

        print(f"Đang tải tokenizer & model 4-bit: {model_name} (dtype={self.compute_dtype}) ...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "right"

        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=self.compute_dtype,
            bnb_4bit_use_double_quant=True,
        )
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            quantization_config=bnb_config,
            device_map="auto",
            trust_remote_code=True,
        )
        self.model.config.use_cache = True
        self.model.eval()
        print("✅ Đã tải mô hình xong!")

    def load_lora_adapter(self, adapter_dir: str | Path) -> None:
        adapter_path = Path(adapter_dir)
        cfg_file = adapter_path / "adapter_config.json"
        if cfg_file.is_file():
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            saved_base = cfg.get("base_model_name_or_path")
            if saved_base and saved_base != self.model_name:
                print(
                    f"⚠️ Cảnh báo: Adapter lưu tại {adapter_path} được train từ '{saved_base}', "
                    f"khác với MODEL_NAME hiện tại ('{self.model_name}'). Hãy bật FORCE_RETRAIN=True nếu lỗi."
                )

        self.model = PeftModel.from_pretrained(self.model, str(adapter_path))
        self.model.config.use_cache = True
        self.model.eval()
        self.is_finetuned = True
        print(f"✅ Đã nạp lại adapter LoRA từ: {adapter_path}")

    def load_or_train_qlora(
        self,
        samples: list[dict],
        adapter_dir: str | Path = "./xoai01_lora_adapter",
        force_retrain: bool = False,
        epochs: int = 3,
        learning_rate: float = 1.5e-4,
    ) -> None:
        """Nếu đã có adapter và force_retrain=False thì nạp lại ngay; ngược lại train mới và lưu đè."""
        adapter_path = Path(adapter_dir)
        if not force_retrain and has_saved_adapter(adapter_path):
            meta_file = adapter_path / "train_metadata.json"
            if meta_file.is_file():
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                print(f"📦 Tìm thấy model đã lưu ({meta.get('trained_at', 'N/A')} | {meta.get('num_samples', '?')} mẫu).")
            else:
                print(f"📦 Tìm thấy model LoRA đã lưu tại: {adapter_path}")
            self.load_lora_adapter(adapter_path)
            return

        if force_retrain and has_saved_adapter(adapter_path):
            print(f"🔁 FORCE_RETRAIN=True: Bắt đầu train lại và ghi đè model tại {adapter_path} ...")
        else:
            print(f"🆕 Chưa có model tại {adapter_path}: Bắt đầu train mới ...")

        self.finetune_qlora(
            samples=samples,
            output_dir=adapter_path,
            epochs=epochs,
            learning_rate=learning_rate,
        )

    def finetune_qlora(
        self,
        samples: list[dict],
        output_dir: str | Path = "./xoai01_lora_adapter",
        epochs: int = 3,
        learning_rate: float = 1.5e-4,
    ) -> None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        self.model.config.use_cache = False
        train_dataset = AssistantOnlyChatDataset(samples, self.tokenizer, max_length=1536)
        n_trainable = sum(1 for x in train_dataset[0]["labels"] if x != -100)
        print(
            f"Dataset: {len(train_dataset)} mẫu | Mẫu đầu: {len(train_dataset[0]['input_ids'])} tokens "
            f"(loss trên {n_trainable} assistant tokens)."
        )

        self.model = prepare_model_for_kbit_training(self.model, use_gradient_checkpointing=True)
        lora_config = LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.1,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        )
        self.model = get_peft_model(self.model, lora_config)
        self.model.print_trainable_parameters()

        # Ghi tạm log trainer ở ổ cục bộ Colab để tránh chậm/lỗi FUSE trên Google Drive
        training_args = TrainingArguments(
            output_dir="./_tmp_trainer_out",
            num_train_epochs=epochs,
            per_device_train_batch_size=2,
            gradient_accumulation_steps=4,
            learning_rate=learning_rate,
            lr_scheduler_type="cosine",
            warmup_steps=5,
            logging_steps=5,
            save_strategy="no",
            fp16=(not self.use_bf16),
            bf16=self.use_bf16,
            optim="paged_adamw_8bit",
            report_to="none",
            seed=42,
        )

        trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=train_dataset,
            data_collator=make_collator(self.tokenizer.pad_token_id),
        )

        print(f"🚀 Bắt đầu Fine-tuning QLoRA ({epochs} epochs trên {len(samples)} mẫu)...")
        trainer.train()

        self.model.save_pretrained(str(out_path))
        self.tokenizer.save_pretrained(str(out_path))
        meta = {
            "base_model": self.model_name,
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "num_samples": len(samples),
            "epochs": epochs,
            "learning_rate": learning_rate,
        }
        (out_path / "train_metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        self.model.config.use_cache = True
        self.model.eval()
        self.is_finetuned = True
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print(f"✅ Hoàn tất Fine-tuning! Adapter LoRA đã lưu tại: {out_path}")

    @torch.inference_mode()
    def ask_ai(self, user_message: str, history: list[dict] | None = None, max_new_tokens: int = 256) -> str:
        if guardrails.is_asking_to_choose(user_message):
            return guardrails.NEUTRAL_REFUSAL_REPLY

        messages = [{"role": "system", "content": data_xoai01.SYSTEM_PROMPT}]
        if not self.is_finetuned:
            messages.extend(guardrails.FEW_SHOT_EXAMPLES)
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        prompt_text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer([prompt_text], return_tensors="pt").to(self.model.device)

        output_ids = self.model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            repetition_penalty=1.05,
            pad_token_id=self.tokenizer.pad_token_id,
            eos_token_id=self.tokenizer.eos_token_id,
        )
        gen_ids = output_ids[0][inputs["input_ids"].shape[1]:]
        reply = self.tokenizer.decode(gen_ids, skip_special_tokens=True).strip()
        return guardrails.postprocess_reply(reply)
