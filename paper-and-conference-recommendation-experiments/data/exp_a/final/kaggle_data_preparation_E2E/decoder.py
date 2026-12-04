"""NF4 decoder; ExpA policy/prompts remain unchanged across five adapters."""
import time


def load_generator(config):
    import torch
    import transformers
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError('Worker must see exactly one CUDA GPU')
    options = dict(revision=config['revision'], cache_dir='/tmp/exp_a_huggingface', trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(config['model'], **options)
    model = AutoModelForCausalLM.from_pretrained(config['model'], **options, use_safetensors=True,
        torch_dtype=torch.float16, device_map={'': 0},
        attn_implementation='eager' if 'gemma-2' in config['model'] else 'sdpa',
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
            bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16))
    if model.config._commit_hash != config['revision']:
        raise ValueError('Base revision differs from trained adapter')
    model = PeftModel.from_pretrained(model, config['adapter_path'], is_trainable=False).eval()
    ends = {tokenizer.eos_token_id}
    vocab = tokenizer.get_vocab()
    for token in ('<|eot_id|>', '<end_of_turn>'):
        if token in vocab:
            ends.add(vocab[token])
    ends = sorted(x for x in ends if x is not None)

    def generate(messages, seed):
        messages = [dict(m) for m in messages]
        if 'gemma-2' in config['model'] and messages[0]['role'] == 'system':
            messages[1]['content'] = messages[0]['content'] + '\n\n' + messages[1]['content']
            messages = messages[1:]
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        encoded = tokenizer(text, add_special_tokens=False, return_tensors='pt').to(model.device)
        length = encoded['input_ids'].shape[-1]
        if length + config['max_new_tokens'] > model.config.max_position_embeddings:
            raise ValueError('Source exceeds context; truncation forbidden')
        start = time.monotonic()
        with torch.inference_mode():
            result = model.generate(**encoded, max_new_tokens=config['max_new_tokens'], do_sample=False,
                eos_token_id=ends, pad_token_id=tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id)[0, length:]
        return tokenizer.decode(result, skip_special_tokens=True).strip(), dict(
            usage=dict(input_tokens=length, output_tokens=len(result)), generation_seconds=time.monotonic() - start,
            reached_token_limit=len(result) == config['max_new_tokens'])

    return generate, dict(model=config['model'], model_revision=config['revision'], adapter_enabled=True,
                          torch_version=torch.__version__, transformers_version=transformers.__version__,
                          quantization='nf4_double_fp16', enable_thinking=False)
