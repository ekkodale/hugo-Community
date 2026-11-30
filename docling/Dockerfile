# HUGO Custom Docling Serve Image (GPU-enabled)
#
# Fixes the upstream onnxruntime issue (GitHub #434):
# The official docling-serve image ships onnxruntime (CPU-only) instead of
# onnxruntime-gpu. This means RapidOCR and other ONNX-based models run on CPU
# even inside the CUDA image, causing ~5x slower OCR performance.
#
# This Dockerfile replaces onnxruntime with onnxruntime-gpu so that
# CUDAExecutionProvider is available and ONNX models run on GPU.

# NOTE: Bumped v1.14.0 -> v1.21.0 for remote VLM pipeline support
# (the `vlm_pipeline_model_api` convert option). Re-verify the onnxruntime-gpu
# patch below still applies/builds against this base before releasing.
FROM ghcr.io/docling-project/docling-serve-cu128:v1.21.0

# Switch to root for package installation
USER root

# Replace onnxruntime (CPU) with onnxruntime-gpu (CUDA)
# The --no-deps flag prevents pip from pulling in conflicting transitive deps.
# We uninstall first to avoid version conflicts between the two packages.
RUN pip uninstall -y onnxruntime && \
    pip install --no-cache-dir onnxruntime-gpu

# Verify that onnxruntime-gpu is installed (not the CPU-only variant).
# We cannot check for CUDAExecutionProvider at build time because the CI agent
# has no GPU — the provider only appears when CUDA libraries are available at
# runtime. Instead we confirm the correct package is installed.
RUN python -c "import importlib.metadata; pkg = importlib.metadata.distribution('onnxruntime-gpu'); print('onnxruntime-gpu version:', pkg.version)" && pip show onnxruntime-gpu | grep -i version

# Switch back to the non-root user from the base image (UID 1001, as defined in the base image)
USER 1001

# The base image already defines ENTRYPOINT/CMD, healthcheck port, etc.
# We only patched the onnxruntime package — everything else is inherited.
