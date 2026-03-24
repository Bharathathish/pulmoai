# =============================================================================
# FILE: predict.py
# PURPOSE: Run inference on a SINGLE chest X-ray image
#
# HOW TO RUN:
#   python predict.py --image "C:\path\to\your\xray.jpg"
#
# Output:
#   Predicted disease class + confidence % for all 5 classes
# =============================================================================

import argparse
import torch
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from vnet_model import VNet2DClassifier
from dataset    import CLASS_NAMES, get_transforms


CONFIG = {
    'checkpoint'  : './checkpoints/best_model.pth',
    'in_channels' : 1,
    'num_classes' : 5,
    'image_size'  : 224,
}

# Friendly display names (replace underscores with spaces)
DISPLAY_NAMES = [n.replace('_', ' ') for n in CLASS_NAMES]


def predict_single(image_path, save_output=True):
    """
    Predict the lung disease class for a single chest X-ray image.

    Args:
        image_path  (str) : Path to the X-ray image file
        save_output (bool): Save a result PNG with the bar chart
    """
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    # ── Load Model ──
    model = VNet2DClassifier(
        in_channels  = CONFIG['in_channels'],
        num_classes  = CONFIG['num_classes'],
        dropout_rate = 0.0   # No dropout during inference
    ).to(device)

    ckpt = torch.load(CONFIG['checkpoint'], map_location=device)
    model.load_state_dict(ckpt['model_state_dict'])
    model.eval()

    # ── Load & Preprocess Image ──
    image_pil    = Image.open(image_path).convert('RGB')
    transform    = get_transforms('test', CONFIG['image_size'])
    image_tensor = transform(image_pil).unsqueeze(0).to(device)  # [1,1,H,W]

    # ── Inference ──
    with torch.no_grad():
        logits = model(image_tensor)                 # [1, 5]
        probs  = torch.softmax(logits, dim=1)[0]     # [5] probabilities
        pred_idx    = torch.argmax(probs).item()
        confidence  = probs[pred_idx].item()
        probs_np    = probs.cpu().numpy()

    # ── Print Result ──
    print("\n" + "="*50)
    print(f"  PREDICTION RESULT")
    print("="*50)
    print(f"  Image : {image_path}")
    print(f"\n  ► Predicted : {DISPLAY_NAMES[pred_idx]}")
    print(f"  ► Confidence: {confidence*100:.2f}%")
    print("\n  All class probabilities:")
    for i, (name, prob) in enumerate(zip(DISPLAY_NAMES, probs_np)):
        bar = '█' * int(prob * 30)
        marker = ' ◄' if i == pred_idx else ''
        print(f"    {name:<25} {prob*100:5.1f}%  {bar}{marker}")
    print("="*50)

    # ── Save result as PNG ──
    if save_output:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        fig.suptitle(f'Prediction: {DISPLAY_NAMES[pred_idx]} '
                     f'({confidence*100:.1f}% confidence)', fontsize=13,
                     color='green')

        # Left: X-ray image
        img_np = np.array(image_pil.convert('L').resize((224, 224)))
        ax1.imshow(img_np, cmap='gray')
        ax1.set_title('Input Chest X-Ray')
        ax1.axis('off')

        # Right: Probability bar chart
        colors = ['tomato' if i == pred_idx else 'steelblue'
                  for i in range(len(CLASS_NAMES))]
        ax2.barh(DISPLAY_NAMES, probs_np, color=colors)
        ax2.set_xlim(0, 1)
        ax2.set_xlabel('Probability')
        ax2.set_title('Class Probabilities')
        ax2.grid(axis='x', alpha=0.3)
        for i, prob in enumerate(probs_np):
            ax2.text(prob + 0.01, i, f'{prob*100:.1f}%', va='center', fontsize=9)

        plt.tight_layout()
        out_path = './prediction_result.png'
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
        print(f"\n  Result image saved: {out_path}")

    return CLASS_NAMES[pred_idx], confidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Predict lung disease from chest X-ray')
    parser.add_argument('--image', type=str, required=True,
                        help='Path to chest X-ray image')
    args = parser.parse_args()

    predict_single(args.image)