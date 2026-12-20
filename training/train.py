"""Dotrenować adapter LoRA na Bieliku 4.5B z kwantyzacją NF4."""
import argparse
import json
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer, TrainingArguments

from training.prepare import main as prepare_data

MODEL = "speakleash/Bielik-4.5B-v3.0-Instruct"
ARTIFACTS = Path(__file__).parent / "artifacts"


def encode(rows, tokenizer, max_length):
    examples = []
    for row in rows:
        messages = row["messages"]
        prompt = (tokenizer.bos_token or "") + "".join(
            f"<|im_start|> {message['role']}\n{message['content']}<|im_end|>\n"
            for message in messages[:-1]
        ) + "<|im_start|> assistant\n"
        prefix = tokenizer.encode(prompt, add_special_tokens=False)
        answer = tokenizer.encode(messages[-1]["content"] + "<|im_end|>", add_special_tokens=False)
        if len(prefix) + len(answer) > max_length:
            raise ValueError(f"Przykład {row['case_id']} przekracza --max-length {max_length}. Zwiększ limit.")
        examples.append({"input_ids": prefix + answer, "labels": [-100] * len(prefix) + answer})
    return examples


def collator(tokenizer):
    def pad(batch):
        width = max(len(row["input_ids"]) for row in batch)
        result = {"input_ids": [], "attention_mask": [], "labels": []}
        for row in batch:
            size = len(row["input_ids"])
            result["input_ids"].append(row["input_ids"] + [tokenizer.pad_token_id] * (width - size))
            result["attention_mask"].append([1] * size + [0] * (width - size))
            result["labels"].append(row["labels"] + [-100] * (width - size))
        return {key: torch.tensor(value, dtype=torch.long) for key, value in result.items()}
    return pad


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", default=None, help="Katalog adaptera do dalszego treningu")
    parser.add_argument("--learning-rate", type=float, default=5e-5)
    parser.add_argument("--steps", type=int, default=1)
    parser.add_argument("--name", default="smoke")
    parser.add_argument("--max-length", type=int, default=512)
    args = parser.parse_args()
    if args.steps < 1 or args.max_length < 128 or not args.name.isidentifier():
        parser.error("Podaj dodatnią liczbę kroków, poprawną nazwę i --max-length co najmniej 128.")
    output = ARTIFACTS / args.name
    if output.exists():
        raise FileExistsError(f"Katalog {output} już istnieje. Wybierz inną nazwę treningu.")
    if not torch.cuda.is_available():
        raise RuntimeError("Kontener nie ma dostępu do CUDA. Wymagana karta NVIDIA.")
    print(torch.cuda.get_device_name(0), flush=True)
    prepare_data()
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"
    train, validation = [encode([json.loads(line) for line in (ARTIFACTS / "data" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()], tokenizer, args.max_length) for name in ("train", "validation")]
    quantization = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                      bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=quantization,
                                                 torch_dtype=torch.bfloat16, device_map={"": 0}, low_cpu_mem_usage=True)
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    # Zamrożone embeddingi i głowica nie potrzebują FP32. Oszczędzić VRAM.
    model.get_input_embeddings().to(torch.bfloat16)
    model.get_output_embeddings().to(torch.bfloat16)
    if args.adapter:
        model = PeftModel.from_pretrained(model, args.adapter, is_trainable=True)
    else:
        model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                                            target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    options = TrainingArguments(output_dir=str(output / "checkpoints"), max_steps=args.steps,
                                per_device_train_batch_size=1, per_device_eval_batch_size=1,
                                gradient_accumulation_steps=4, gradient_checkpointing=True,
                                gradient_checkpointing_kwargs={"use_reentrant": False},
                                learning_rate=args.learning_rate, bf16=True, optim="paged_adamw_8bit",
                                logging_steps=1, save_strategy="steps" if args.steps > 1 else "no",
                                save_steps=max(1, args.steps // 4), save_total_limit=2,
                                eval_strategy="no", label_names=["labels"],
                                report_to=[], seed=42, prediction_loss_only=True)
    trainer = Trainer(model=model, args=options, train_dataset=train, eval_dataset=validation,
                      data_collator=collator(tokenizer))
    train_result = trainer.train()
    model.save_pretrained(output / "adapter")
    tokenizer.save_pretrained(output / "adapter")
    metrics = {"train": train_result.metrics}
    if args.steps > 1:
        metrics["validation"] = trainer.evaluate()
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Adapter zapisany: {output / 'adapter'}", flush=True)


if __name__ == "__main__":
    main()
