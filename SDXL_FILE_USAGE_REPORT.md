# SDXL file usage report

Verified: 2026-08-16 (rechecked)  
Model folder: model-cache/sdxl-base-1.0  
Artifact mode: external reference  
Current artifact SHA-256: 6fb85f6fe74269d699744c889899f2c3b3ba898f9ef9002bed9c5b2c0f944804

## Verification basis

The current native worker loads this folder with:

~~~python
DiffusionPipeline.from_pretrained(
    artifact_path,
    torch_dtype=torch.float16,
    variant="fp16",
    use_safetensors=True,
    local_files_only=True,
)
~~~

The folder model_index.json declares a StableDiffusionXLPipeline with seven components: scheduler, two text encoders, two tokenizers, UNet, and VAE. The live worker loaded that pipeline and produced two same-seed PNGs through the application generation API. The hash assertion is scoped to repeated jobs in the same worker session:

- jobs bef3c124a1cb4ccea2167544f8b8ea81 and e72c5a71f194439eae3ed28c3fc9504f
- seed 12345, size 768x768, 20 steps
- both PNGs SHA-256: 3AFD9BEB93321B0B4E7C9CA29C538128ADF20F61CA5A551C9B007BE1682A701A

The current adapter is therefore using the Diffusers directory-format fp16 safetensors path, not the single-file checkpoint, ONNX, OpenVINO, Flax, or full-precision alternatives.

## Keep for the current native adapter

These 18 files are the runtime set for this exact loader configuration:

~~~text
model_index.json
scheduler/scheduler_config.json
text_encoder/config.json
text_encoder/model.fp16.safetensors
text_encoder_2/config.json
text_encoder_2/model.fp16.safetensors
tokenizer/merges.txt
tokenizer/special_tokens_map.json
tokenizer/tokenizer_config.json
tokenizer/vocab.json
tokenizer_2/merges.txt
tokenizer_2/special_tokens_map.json
tokenizer_2/tokenizer_config.json
tokenizer_2/vocab.json
unet/config.json
unet/diffusion_pytorch_model.fp16.safetensors
vae/config.json
vae/diffusion_pytorch_model.fp16.safetensors
~~~

Measured size: 6,941,187,536 bytes, approximately 6.46 GiB.

## Not required by the current adapter

The original download contained 117 files totaling 76,912,786,084 bytes (71.63 GiB). After the verified cleanup, the current on-disk folder contains only the 18 runtime files listed above. The following historical inventory identifies files that were not required by the loader and were candidates for removal:

- Root single-file checkpoints:
  - sd_xl_base_1.0.safetensors
  - sd_xl_base_1.0_0.9vae.safetensors
- Full-precision, Flax, ONNX, and OpenVINO alternatives under:
  - unet/
  - text_encoder/
  - text_encoder_2/
  - vae/
- Alternate VAE exports:
  - vae_1_0/
  - vae_encoder/
  - vae_decoder/
- Optional LoRA:
  - sd_xl_offset_example-lora_1.0.safetensors
- Example and preview media:
  - 01.png
  - comparison.png
  - pipeline.png
- Human-facing metadata:
  - README.md
  - .gitattributes
  - .cache/huggingface/
  - LICENSE.md is not needed at runtime, but should normally be retained for license compliance.

Historical candidate-removal size including optional docs/cache: 69,971,598,548 bytes, approximately 65.17 GiB.

## Safe cleanup procedure

Do not remove files while the native backend or worker is running.

1. Keep the 18 runtime files above.
2. Keep LICENSE.md unless the source license is preserved elsewhere.
3. Stop the backend before deleting candidates.
4. After deletion, re-reference the folder so the artifact manager recomputes its size, file count, and SHA-256:
   POST /api/v1/models/native-image-placeholder/artifact/reference with {"source_path":"D:\\AI Character Studio\\model-cache\\sdxl-base-1.0"}
5. Restart the native backend and confirm the model status is verified/available before generating again.

Deleting files changes the external-reference SHA-256, so the existing artifact manifest will intentionally become a mismatch until the folder is re-referenced. This report does not delete anything.
## Native identity adapter files

The live native identity verification uses this separate adapter set:

~~~text
model-cache/ip-adapter-plus-sdxl/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors
model-cache/ip-adapter-plus-sdxl/image_encoder/config.json
model-cache/ip-adapter-plus-sdxl/image_encoder/model.safetensors
~~~

The active encoder reports `hidden_size: 1280`, matching the ViT-H adapter. The former mismatched encoder is preserved at `image_encoder-bigG` for recovery but is not loaded by the worker. The duplicate `image_encoder/pytorch_model.bin` is not present in the active folder and is not required when `model.safetensors` is available.