# =============================================================================
# FILE: evaluate.py
# PURPOSE: Evaluate trained V-Net on the test set
# =============================================================================

import os
import numpy as np
import torch
from torch.utils.data import DataLoader
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

from vnet_model import VNet2DClassifier
from dataset    import LungDiseaseDataset, CLASS_NAMES


# =============================================================================
# CONFIGURATION
# =============================================================================

CONFIG = {
    'data_root'   : r"C:\Users\91709\Downloads\lung dataset\Lung Disease Dataset",
    'checkpoint'  : './checkpoints/best_model.pth',
    'output_dir'  : './eval_outputs',
    'in_channels' : 1,
    'num_classes' : 5,
    'dropout_rate': 0.0,
    'image_size'  : 224,
    'batch_size'  : 16,
    'num_workers' : 0,
}


# =============================================================================
# FUNCTION: plot_confusion_matrix
# =============================================================================

def plot_confusion_matrix(cm, class_names, save_path):
    cm_norm = cm.astype('float') / cm.sum(axis=1, keepdims=True)

    fig, axes = plt.subplots(1, 2, figsize=(18, 7))
    fig.suptitle('V-Net Confusion Matrix — Lung Disease Classification', fontsize=14)

    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names,
                ax=axes[0])
    axes[0].set_title('Raw Counts')
    axes[0].set_ylabel('True Label')
    axes[0].set_xlabel('Predicted Label')
    axes[0].tick_params(axis='x', rotation=30)

    sns.heatmap(cm_norm, annot=True, fmt='.2f', cmap='Greens',
                xticklabels=class_names, yticklabels=class_names,
                ax=axes[1], vmin=0, vmax=1)
    axes[1].set_title('Normalized (Recall per Class)')
    axes[1].set_ylabel('True Label')
    axes[1].set_xlabel('Predicted Label')
    axes[1].tick_params(axis='x', rotation=30)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[Eval] Confusion matrix saved: {save_path}")


# =============================================================================
# FUNCTION: plot_per_class_bars
# =============================================================================

def plot_per_class_bars(report_dict, class_names, save_path):
    precisions = [report_dict[name]['precision'] for name in class_names]
    recalls    = [report_dict[name]['recall']    for name in class_names]
    f1_scores  = [report_dict[name]['f1-score']  for name in class_names]

    x = np.arange(len(class_names))
    w = 0.25

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.bar(x - w, precisions, w, label='Precision', color='steelblue')
    ax.bar(x,     recalls,    w, label='Recall',    color='mediumseagreen')
    ax.bar(x + w, f1_scores,  w, label='F1-Score',  color='tomato')

    ax.set_xticks(x)
    ax.set_xticklabels([n.replace('_', '\n') for n in class_names], fontsize=10)
    ax.set_ylabel('Score')
    ax.set_ylim(0, 1.1)
    ax.set_title('Per-Class Metrics — V-Net Lung Disease Classifier')
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"[Eval] Per-class bar chart saved: {save_path}")


# =============================================================================
# MAIN EVALUATION
# =============================================================================

def evaluate():

    os.makedirs(CONFIG['output_dir'], exist_ok=True)

    # 1. Device
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"[Eval] Device: {device}")

    # 2. Test Dataset
    test_dataset = LungDiseaseDataset(
        root_dir   = CONFIG['data_root'],
        split      = 'test',
        image_size = CONFIG['image_size']
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size  = CONFIG['batch_size'],
        shuffle     = False,
        num_workers = CONFIG['num_workers'],
        pin_memory  = False,
    )

    # 3. Load Model
    model = VNet2DClassifier(
        in_channels  = CONFIG['in_channels'],
        num_classes  = CONFIG['num_classes'],
        dropout_rate = CONFIG['dropout_rate']
    ).to(device)

    ckpt = torch.load(CONFIG['checkpoint'], map_location=device)
    model.load_state_dict(ckpt['model_state_dict'])

    print(f"[Eval] Loaded checkpoint | "
          f"Trained epoch: {ckpt['epoch']} | "
          f"Val acc: {ckpt['val_acc']:.4f}")

    model.eval()

    # 4. Run Inference
    all_preds  = []
    all_labels = []
    all_probs  = []

    print("\n[Eval] Running inference on test set...")

    with torch.no_grad():
        for images, labels in test_loader:
            images = images.to(device)
            labels = labels.to(device)

            logits = model(images)
            probs  = torch.softmax(logits, dim=1)
            preds  = torch.argmax(probs, dim=1)

            all_preds.extend(preds.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
            all_probs.extend(probs.cpu().numpy())

    all_preds  = np.array(all_preds)
    all_labels = np.array(all_labels)
    all_probs  = np.array(all_probs)

    # 5. Compute Metrics
    overall_acc = accuracy_score(all_labels, all_preds)
    cm          = confusion_matrix(all_labels, all_preds)

    report_str  = classification_report(
        all_labels, all_preds,
        target_names = CLASS_NAMES,
        digits       = 4
    )
    report_dict = classification_report(
        all_labels, all_preds,
        target_names = CLASS_NAMES,
        output_dict  = True
    )

    # 6. Print Results
    print("\n" + "="*65)
    print("  TEST SET RESULTS")
    print("="*65)
    print(f"\n  Overall Accuracy: {overall_acc:.4f} ({overall_acc*100:.2f}%)\n")
    print(report_str)
    print("="*65)

    # 7. Save Reports
    plot_confusion_matrix(
        cm, CLASS_NAMES,
        save_path = os.path.join(CONFIG['output_dir'], 'confusion_matrix.png')
    )

    plot_per_class_bars(
        report_dict, CLASS_NAMES,
        save_path = os.path.join(CONFIG['output_dir'], 'per_class_metrics.png')
    )

    report_txt = os.path.join(CONFIG['output_dir'], 'classification_report.txt')
    with open(report_txt, 'w') as f:
        f.write(f"Overall Accuracy: {overall_acc:.4f}\n\n")
        f.write(report_str)
    print(f"[Eval] Text report saved: {report_txt}")

    np.save(os.path.join(CONFIG['output_dir'], 'predictions.npy'),   all_preds)
    np.save(os.path.join(CONFIG['output_dir'], 'probabilities.npy'), all_probs)
    np.save(os.path.join(CONFIG['output_dir'], 'ground_truth.npy'),  all_labels)

    print(f"\n[Eval] All outputs saved to: {CONFIG['output_dir']}/")


if __name__ == '__main__':
    evaluate()