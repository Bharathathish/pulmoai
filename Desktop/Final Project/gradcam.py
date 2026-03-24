# =============================================================================
# FILE: gradcam.py
# PURPOSE: Grad-CAM (Gradient-weighted Class Activation Mapping) for V-Net
#
# What it does:
#   - Hooks into the LAST convolutional layer of V-Net
#   - Computes gradients of the predicted class score w.r.t. that layer
#   - Creates a heatmap showing WHICH regions of the X-ray influenced the diagnosis
#   - Overlays the heatmap on the original X-ray and returns a base64 PNG
#
# INSTALL:
#   pip install opencv-python-headless numpy
#
# USAGE:
#   from gradcam import generate_gradcam
#   result_b64 = generate_gradcam(model, pil_image, pred_idx, IMAGE_SIZE, DEVICE)
# =============================================================================

import io
import numpy as np
import torch
import torch.nn.functional as F
import cv2
from PIL import Image
import base64


class GradCAM:
    """
    Grad-CAM implementation that hooks into the last encoder conv block.
    Works with any model that has a feature extractor + classifier head.
    """

    def __init__(self, model, target_layer):
        """
        Args:
            model        : The V-Net model (in eval mode)
            target_layer : The specific nn.Module layer to hook
                           (last encoder ResidualBlock in VNet2DClassifier)
        """
        self.model        = model
        self.target_layer = target_layer
        self.gradients    = None   # dScore/dActivation
        self.activations  = None   # Forward pass feature maps

        # Register hooks
        self._fwd_hook = target_layer.register_forward_hook(self._save_activation)
        self._bwd_hook = target_layer.register_full_backward_hook(self._save_gradient)

    def _save_activation(self, module, input, output):
        """Forward hook — saves the feature maps."""
        self.activations = output.detach()

    def _save_gradient(self, module, grad_input, grad_output):
        """Backward hook — saves the gradients flowing through this layer."""
        self.gradients = grad_output[0].detach()

    def generate(self, input_tensor, class_idx):
        """
        Generate a Grad-CAM heatmap.

        Args:
            input_tensor : [1, C, H, W] tensor (preprocessed image)
            class_idx    : int — index of the target class

        Returns:
            cam : np.ndarray [H, W] float32, values in [0, 1]
        """
        self.model.eval()

        # ── Forward pass ──
        input_tensor.requires_grad_(True)
        logits = self.model(input_tensor)                       # [1, num_classes]

        # ── Zero all existing gradients ──
        self.model.zero_grad()

        # ── Backward for target class score ──
        score = logits[0, class_idx]
        score.backward(retain_graph=False)

        # ── Pool gradients over spatial dims [B, C, H, W] → [B, C] ──
        # Global Average Pooling of gradients
        pooled_grads = self.gradients.mean(dim=[0, 2, 3])       # [C]

        # ── Weight activations by gradient ──
        activation = self.activations[0]                        # [C, H, W]
        for i in range(activation.shape[0]):
            activation[i] *= pooled_grads[i]

        # ── Average over channels, ReLU (only positive influence) ──
        cam = activation.mean(dim=0)                            # [H, W]
        cam = F.relu(cam)

        # ── Normalise to [0, 1] ──
        cam_np = cam.cpu().numpy()
        if cam_np.max() > 0:
            cam_np = (cam_np - cam_np.min()) / (cam_np.max() - cam_np.min() + 1e-8)

        return cam_np.astype(np.float32)

    def remove_hooks(self):
        """Clean up hooks after use."""
        self._fwd_hook.remove()
        self._bwd_hook.remove()


def get_target_layer(model):
    """
    Find the last encoder ResidualBlock in the VNet2DClassifier.
    This gives the richest spatial features before global pooling.
    
    The V-Net encoder has stages: encoder_stages is a ModuleList.
    We target the conv inside the last encoder stage's ResidualBlock.
    """
    # Try to get the last encoder stage's conv block
    try:
        # encoder_stages[-1] is the last EncoderStage
        # Each EncoderStage has a ResidualBlock with conv2
        last_stage = model.encoder_stages[-1]
        # The ResidualBlock inside the EncoderStage
        return last_stage.res_block.conv2
    except AttributeError:
        pass

    # Fallback: find the last Conv2d in the model
    last_conv = None
    for module in model.modules():
        if isinstance(module, torch.nn.Conv2d):
            last_conv = module
    return last_conv


def generate_gradcam(model, pil_image, pred_idx, image_size, device, transform):
    """
    Full pipeline: PIL image → Grad-CAM overlay → base64 PNG string.

    Args:
        model       : VNet2DClassifier (loaded, eval mode)
        pil_image   : PIL.Image — the original uploaded X-ray
        pred_idx    : int — predicted class index
        image_size  : int — model input size (224)
        device      : torch.device
        transform   : torchvision transform pipeline

    Returns:
        overlay_b64 : str — base64-encoded PNG of heatmap overlaid on X-ray
        cam_b64     : str — base64-encoded PNG of raw heatmap only
    """

    # ── 1. Prepare input tensor ──
    input_tensor = transform(pil_image.convert('RGB')).unsqueeze(0).to(device)
    input_tensor.requires_grad_(True)

    # ── 2. Get target layer ──
    target_layer = get_target_layer(model)
    if target_layer is None:
        raise ValueError("Could not find a target layer for Grad-CAM in this model.")

    # ── 3. Run Grad-CAM ──
    gcam = GradCAM(model, target_layer)
    try:
        cam = gcam.generate(input_tensor, pred_idx)   # [h, w] float32 in [0,1]
    finally:
        gcam.remove_hooks()

    # ── 4. Resize CAM to original image size ──
    orig_w, orig_h = pil_image.size
    cam_resized = cv2.resize(cam, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)
    cam_resized = np.clip(cam_resized, 0, 1)

    # ── 5. Convert original X-ray to grayscale numpy ──
    xray_gray = np.array(pil_image.convert('L'))           # [H, W] uint8
    xray_rgb  = cv2.cvtColor(xray_gray, cv2.COLOR_GRAY2RGB)  # [H, W, 3]

    # ── 6. Apply COLORMAP_JET to the CAM ──
    # Scale to uint8 [0, 255]
    cam_uint8 = (cam_resized * 255).astype(np.uint8)

    # Use JET colormap: blue=low attention, red=high attention
    heatmap = cv2.applyColorMap(cam_uint8, cv2.COLORMAP_JET)  # [H, W, 3] BGR
    heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)          # → RGB

    # ── 7. Overlay heatmap on X-ray ──
    # Alpha blend: heatmap shows disease region, grayscale X-ray shows anatomy
    alpha      = 0.45   # heatmap opacity
    beta       = 0.55   # x-ray opacity
    xray_float = xray_rgb.astype(np.float32)
    heat_float = heatmap.astype(np.float32)
    overlay    = (beta * xray_float + alpha * heat_float).astype(np.uint8)

    # ── 8. Add colour bar legend on the right side ──
    bar_width  = max(24, orig_w // 16)
    bar_height = orig_h
    bar        = np.zeros((bar_height, bar_width, 3), dtype=np.uint8)
    for row in range(bar_height):
        # top = high activation (red), bottom = low (blue)
        val  = int(255 * (1 - row / bar_height))
        color = cv2.applyColorMap(np.array([[val]], dtype=np.uint8), cv2.COLORMAP_JET)[0, 0]
        bar[row, :] = cv2.cvtColor(
            color.reshape(1,1,3), cv2.COLOR_BGR2RGB
        ).reshape(3)

    # Add "HIGH" / "LOW" text labels on the bar
    font       = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = max(0.25, orig_h / 1200)
    cv2.putText(bar, 'H', (2, 14), font, font_scale, (255,255,255), 1, cv2.LINE_AA)
    cv2.putText(bar, 'L', (2, bar_height - 6), font, font_scale, (255,255,255), 1, cv2.LINE_AA)

    # Concatenate overlay + bar
    final_image = np.concatenate([overlay, bar], axis=1)

    # ── 9. Encode final overlay to base64 ──
    overlay_pil = Image.fromarray(final_image)
    buf = io.BytesIO()
    overlay_pil.save(buf, format='PNG', optimize=True)
    overlay_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

    # ── 10. Also encode raw heatmap only (no x-ray) ──
    heatmap_pil = Image.fromarray(heatmap)
    buf2 = io.BytesIO()
    heatmap_pil.save(buf2, format='PNG', optimize=True)
    cam_b64 = base64.b64encode(buf2.getvalue()).decode('utf-8')

    return overlay_b64, cam_b64


def generate_gradcam_safe(model, pil_image, pred_idx, image_size, device, transform):
    """
    Wrapper with error handling. Returns (overlay_b64, cam_b64, error_msg).
    error_msg is None on success, string on failure.
    """
    try:
        overlay_b64, cam_b64 = generate_gradcam(
            model, pil_image, pred_idx, image_size, device, transform
        )
        return overlay_b64, cam_b64, None
    except Exception as e:
        return None, None, str(e)