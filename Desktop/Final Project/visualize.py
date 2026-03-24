# =============================================================================
# FILE: visualize.py
# PURPOSE: Visualize training curves, sample predictions, and Grad-CAM heatmaps
#
# HOW TO RUN:
#   python visualize.py
# =============================================================================

import os
import csv
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from torchvision import transforms

from vnet_model import VNet2DClassifier
from dataset    import LungDiseaseDataset, CLASS_NAMES, get_transforms


# =============================================================================
# CONFIG
# =============================================================================

CONFIG = {
    'data_root'    : r"C:\Users\91709\Downloads\lung dataset\Lung Disease Dataset",
    'checkpoint'   : './checkpoints/best_model.pth',
    'log_file'     : './training_log.csv',
    'output_dir'   : './visualizations',
    'in_channels'  : 1,
    'num_classes'  : 5,
    'image_size'   : 224,
}


# =============================================================================
# FUNCTION: plot_training_curves
# =============================================================================

def plot_training_curves(log_path, save_path):
    """
    Read training_log.csv and plot loss + accuracy curves for train and val.
    """
    if not os.path.exists(log_path):
        print(f"[Viz] Log not found: {log_path}")
        return

    epochs = []; train_loss=[]; train_acc=[]
    val_loss=[]; val_acc=[]

    with open(log_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            epochs.append(int(row['epoch']))
            train_loss.append(float(row['train_loss']))
            train_acc.append(float(row['train_acc']))
            val_loss.append(float(row['val_loss']))
            val_acc.append(float(row['val_acc']))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle('V-Net Training Curves — Lung Disease Classification', fontsize=13)

    # Loss plot
    ax1.plot(epochs, train_loss, label='Train Loss', color='steelblue', lw=2)
    ax1.plot(epochs, val_loss,   label='Val Loss',   color='tomato',    lw=2)
    ax1.set_xlabel('Epoch'); ax1.set_ylabel('CrossEntropy Loss')
    ax1.set_title('Loss'); ax1.legend(); ax1.grid(alpha=0.3)

    # Accuracy plot
    ax2.plot(epochs, train_acc, label='Train Acc', color='steelblue', lw=2)
    ax2.plot(epochs, val_acc,   label='Val Acc',   color='tomato',    lw=2)
    ax2.set_xlabel('Epoch'); ax2.set_ylabel('Accuracy')
    ax2.set_title('Accuracy'); ax2.set_ylim(0, 1); ax2.legend(); ax2.grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[Viz] Training curves saved: {save_path}")


# =============================================================================
# FUNCTION: plot_sample_predictions
# Shows a grid of test images with predicted vs true labels
# =============================================================================

def plot_sample_predictions(model, dataset, device, num_samples=20,
                            save_path='./sample_predictions.png'):
    """
    Plot a grid of sample images with their true and predicted class labels.
    Green title = correct prediction. Red title = wrong prediction.
    """
    model.eval()
    transform = get_transforms('test', CONFIG['image_size'])

    # Collect up to num_samples random samples from the dataset
    indices = np.random.choice(len(dataset), size=min(num_samples, len(dataset)),
                                replace=False)

    cols = 5
    rows = (len(indices) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(4*cols, 4*rows))
    axes = axes.flatten()

    for plot_i, idx in enumerate(indices):
        img_path, true_label = dataset.samples[idx]

        # Load and preprocess
        image_pil    = Image.open(img_path).convert('RGB')
        image_tensor = transform(image_pil).unsqueeze(0).to(device)  # [1,1,H,W]

        # Inference
        with torch.no_grad():
            logits = model(image_tensor)                      # [1, 5]
            probs  = torch.softmax(logits, dim=1)[0]          # [5]
            pred_label = torch.argmax(probs).item()
            confidence = probs[pred_label].item()

        # Display image
        img_np = np.array(image_pil.convert('L').resize((224, 224)))
        axes[plot_i].imshow(img_np, cmap='gray')

        # Color title: green = correct, red = wrong
        color = 'green' if pred_label == true_label else 'red'
        axes[plot_i].set_title(
            f"True: {CLASS_NAMES[true_label].replace('_',' ')}\n"
            f"Pred: {CLASS_NAMES[pred_label].replace('_',' ')}\n"
            f"Conf: {confidence:.2f}",
            fontsize=8, color=color
        )
        axes[plot_i].axis('off')

    # Hide unused subplots
    for j in range(plot_i + 1, len(axes)):
        axes[j].axis('off')

    plt.suptitle('Sample Predictions (Green=Correct, Red=Wrong)', fontsize=13)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[Viz] Sample predictions saved: {save_path}")


# =============================================================================
# FUNCTION: plot_class_distribution
# Bar chart of how many images per class in each split
# =============================================================================

def plot_class_distribution(root_dir, save_path):
    """
    Show how many images each class has across train / val / test.
    """
    from collections import defaultdict
    counts = defaultdict(dict)   # counts[split][class] = count

    for split in ['train', 'val', 'test']:
        ds = LungDiseaseDataset(root_dir, split=split)
        from collections import Counter
        c = Counter(label for _, label in ds.samples)
        for idx, name in enumerate(CLASS_NAMES):
            counts[split][name] = c.get(idx, 0)

    x = np.arange(len(CLASS_NAMES))
    w = 0.25

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.bar(x - w,  [counts['train'][n] for n in CLASS_NAMES], w,
           label='Train', color='steelblue')
    ax.bar(x,      [counts['val'][n]   for n in CLASS_NAMES], w,
           label='Val',   color='mediumseagreen')
    ax.bar(x + w,  [counts['test'][n]  for n in CLASS_NAMES], w,
           label='Test',  color='tomato')

    ax.set_xticks(x)
    ax.set_xticklabels([n.replace('_', '\n') for n in CLASS_NAMES], fontsize=10)
    ax.set_ylabel('Number of Images')
    ax.set_title('Dataset Class Distribution')
    ax.legend(); ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[Viz] Class distribution saved: {save_path}")


# =============================================================================
# MAIN
# =============================================================================

if __name__ == '__main__':
    os.makedirs(CONFIG['output_dir'], exist_ok=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    # 1. Training curves
    plot_training_curves(
        CONFIG['log_file'],
        os.path.join(CONFIG['output_dir'], 'training_curves.png')
    )

    # 2. Dataset class distribution
    plot_class_distribution(
        CONFIG['data_root'],
        os.path.join(CONFIG['output_dir'], 'class_distribution.png')
    )

    # 3. Sample predictions (needs trained model)
    if os.path.exists(CONFIG['checkpoint']):
        model = VNet2DClassifier(
            in_channels  = CONFIG['in_channels'],
            num_classes  = CONFIG['num_classes'],
            dropout_rate = 0.0
        ).to(device)

        ckpt = torch.load(CONFIG['checkpoint'], map_location=device)
        model.load_state_dict(ckpt['model_state_dict'])

        test_ds = LungDiseaseDataset(
            CONFIG['data_root'], split='test',
            image_size=CONFIG['image_size']
        )

        plot_sample_predictions(
            model, test_ds, device,
            num_samples=20,
            save_path=os.path.join(CONFIG['output_dir'], 'sample_predictions.png')
        )

    print(f"\n[Viz] All visualizations saved to: {CONFIG['output_dir']}/")