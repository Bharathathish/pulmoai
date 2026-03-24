# =============================================================================
# FILE: train.py
# PURPOSE: Train V-Net classifier on 5-class lung disease chest X-rays
#
# HOW TO RUN:
#   python train.py
#
# What this does:
#   1. Loads train + val datasets from your folder structure
#   2. Builds the V-Net 2D classifier model
#   3. Trains with CrossEntropy loss + class weighting for imbalance
#   4. Validates after every epoch (accuracy + loss)
#   5. Saves best model checkpoint
#   6. Logs all metrics to CSV for plotting
# =============================================================================

import os
import csv
import time
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from collections import Counter

from vnet_model import VNet2DClassifier
from dataset    import LungDiseaseDataset, CLASS_NAMES


# =============================================================================
# CONFIGURATION — Edit these to match your setup
# =============================================================================

CONFIG = {
    # ── Paths ──
   'data_root' : r"C:\Users\91709\Downloads\lung dataset\Lung Disease Dataset",
    'checkpoint_dir' : './checkpoints',
    'log_file'       : './training_log.csv',

    # ── Model ──
    'in_channels'    : 1,      # Grayscale chest X-rays → 1 channel
    'num_classes'    : 5,      # 5 lung disease classes
    'dropout_rate'   : 0.5,    # Dropout in classifier head

    # ── Image ──
    'image_size'     : 224,    # Resize all images to 224×224

    # ── Training ──
    'epochs'         : 10,
    'batch_size'     : 16,     # Increase to 32 if you have enough GPU RAM
    'lr'             : 1e-3,   # Initial learning rate
    'weight_decay'   : 1e-4,   # L2 regularization

    

    # ── Hardware ──
    'num_workers'    : 4,      # Parallel data loading (set 0 on Windows if errors)

    # ── Checkpointing ──
    'save_every'     : 5,      # Save checkpoint every N epochs
}


# =============================================================================
# HELPER: compute_class_weights
# Computes inverse-frequency weights for each class to handle imbalance.
# Classes with fewer samples get higher weights in the loss function.
# =============================================================================

def compute_class_weights(dataset, num_classes, device):
    """
    Compute class weights inversely proportional to class frequencies.

    Formula:  weight[c] = total_samples / (num_classes * count[c])

    Args:
        dataset    : LungDiseaseDataset instance
        num_classes: Number of classes
        device     : torch.device

    Returns:
        torch.Tensor of shape [num_classes] on the given device
    """
    # Count samples per class
    label_counts = Counter(label for _, label in dataset.samples)

    total = len(dataset)   # Total number of samples

    weights = []
    for c in range(num_classes):
        count = label_counts.get(c, 1)                    # Avoid division by zero
        w = total / (num_classes * count)                 # Inverse frequency
        weights.append(w)

    weight_tensor = torch.tensor(weights, dtype=torch.float32).to(device)

    print(f"\n[Train] Class weights for imbalanced training:")
    for i, (name, w) in enumerate(zip(CLASS_NAMES, weights)):
        print(f"  [{i}] {name:<25}: {w:.4f}")

    return weight_tensor


# =============================================================================
# HELPER: compute_accuracy
# Computes top-1 accuracy over a batch.
# =============================================================================

def compute_accuracy(logits, labels):
    """
    Compute classification accuracy for a batch.

    Args:
        logits (torch.Tensor): [B, num_classes] raw model output
        labels (torch.Tensor): [B] ground truth class indices

    Returns:
        float: Accuracy in range [0.0, 1.0]
    """
    preds   = torch.argmax(logits, dim=1)    # Predicted class = highest logit
    correct = (preds == labels).sum().item() # Count correct predictions
    return correct / labels.size(0)          # Fraction correct


# =============================================================================
# MAIN TRAINING FUNCTION
# =============================================================================

def train():

    os.makedirs(CONFIG['checkpoint_dir'], exist_ok=True)

    # ── 1. Device ──
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"[Train] Device: {device}")
    if device.type == 'cuda':
        print(f"[Train] GPU: {torch.cuda.get_device_name(0)}")

    # ── 2. Datasets ──
    print("\n[Train] Loading datasets...")

    train_dataset = LungDiseaseDataset(
        root_dir   = CONFIG['data_root'],
        split      = 'train',
        image_size = CONFIG['image_size']
    )

    val_dataset = LungDiseaseDataset(
        root_dir   = CONFIG['data_root'],
        split      = 'val',
        image_size = CONFIG['image_size']
    )

    # ── 3. DataLoaders ──
    train_loader = DataLoader(
        train_dataset,
        batch_size  = CONFIG['batch_size'],
        shuffle     = True,            # Shuffle training data every epoch
        num_workers = CONFIG['num_workers'],
        pin_memory  = True             # Faster CPU→GPU transfer
    )

    val_loader = DataLoader(
        val_dataset,
        batch_size  = CONFIG['batch_size'],
        shuffle     = False,
        num_workers = CONFIG['num_workers'],
        pin_memory  = True
    )

    # ── 4. Model ──
    model = VNet2DClassifier(
        in_channels  = CONFIG['in_channels'],
        num_classes  = CONFIG['num_classes'],
        dropout_rate = CONFIG['dropout_rate']
    ).to(device)

    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\n[Train] V-Net parameters: {total_params:,}")

    # ── 5. Loss Function with class weighting ──
    class_weights = compute_class_weights(
        train_dataset, CONFIG['num_classes'], device
    )
    # CrossEntropyLoss with weights: penalizes mistakes on rare classes more
    criterion = nn.CrossEntropyLoss(weight=class_weights)

    # ── 6. Optimizer ──
    # Adam: adaptive learning rates, works well out of the box
    optimizer = optim.Adam(
        model.parameters(),
        lr           = CONFIG['lr'],
        weight_decay = CONFIG['weight_decay']
    )

    # ── 7. LR Scheduler ──
    # Cosine annealing: smoothly decays LR to near-zero over all epochs
    # Better than step decay for this type of task
    scheduler = optim.lr_scheduler.CosineAnnealingLR(
        optimizer,
        T_max = CONFIG['epochs'],   # Full cosine cycle over all epochs
        eta_min = 1e-6              # Minimum LR
    )

    # ── 8. CSV Logger ──
    with open(CONFIG['log_file'], 'w', newline='') as f:
        csv.writer(f).writerow(
            ['epoch', 'train_loss', 'train_acc',
             'val_loss',   'val_acc', 'lr']
        )

    # ── 9. Training Loop ──
    best_val_acc  = 0.0
    best_val_loss = float('inf')

    for epoch in range(1, CONFIG['epochs'] + 1):
        t_start = time.time()

        # ── 9a. TRAIN ──
        model.train()
        train_loss_sum = 0.0
        train_acc_sum  = 0.0

        for batch_idx, (images, labels) in enumerate(train_loader):
            images = images.to(device)   # [B, 1, 224, 224]
            labels = labels.to(device)   # [B]

            logits = model(images)       # [B, 5]  raw class scores

            loss = criterion(logits, labels)   # CrossEntropy loss

            optimizer.zero_grad()   # Clear previous gradients
            loss.backward()         # Compute gradients

            # Gradient clipping: prevents exploding gradients
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)

            optimizer.step()        # Update weights

            acc = compute_accuracy(logits, labels)

            train_loss_sum += loss.item()
            train_acc_sum  += acc

            # Print every 20 batches
            if (batch_idx + 1) % 20 == 0:
                print(f"  Ep[{epoch}/{CONFIG['epochs']}] "
                      f"Batch[{batch_idx+1}/{len(train_loader)}] "
                      f"Loss:{loss.item():.4f} Acc:{acc:.4f}")

        avg_train_loss = train_loss_sum / len(train_loader)
        avg_train_acc  = train_acc_sum  / len(train_loader)

        # ── 9b. VALIDATE ──
        model.eval()
        val_loss_sum = 0.0
        val_acc_sum  = 0.0

        with torch.no_grad():
            for images, labels in val_loader:
                images = images.to(device)
                labels = labels.to(device)

                logits = model(images)
                loss   = criterion(logits, labels)
                acc    = compute_accuracy(logits, labels)

                val_loss_sum += loss.item()
                val_acc_sum  += acc

        avg_val_loss = val_loss_sum / len(val_loader)
        avg_val_acc  = val_acc_sum  / len(val_loader)

        # ── 9c. LR Step ──
        scheduler.step()
        current_lr = optimizer.param_groups[0]['lr']

        # ── 9d. Log ──
        elapsed = time.time() - t_start
        print(f"\n{'='*65}")
        print(f"Epoch {epoch:03d}/{CONFIG['epochs']}  |  Time: {elapsed:.1f}s")
        print(f"  Train → Loss: {avg_train_loss:.4f}  Acc: {avg_train_acc:.4f}")
        print(f"  Val   → Loss: {avg_val_loss:.4f}  Acc: {avg_val_acc:.4f}")
        print(f"  LR: {current_lr:.6f}")
        print(f"{'='*65}\n")

        with open(CONFIG['log_file'], 'a', newline='') as f:
            csv.writer(f).writerow([
                epoch, avg_train_loss, avg_train_acc,
                avg_val_loss, avg_val_acc, current_lr
            ])

        # ── 9e. Save best model ──
        if avg_val_acc > best_val_acc:
            best_val_acc  = avg_val_acc
            best_val_loss = avg_val_loss
            path = os.path.join(CONFIG['checkpoint_dir'], 'best_model.pth')
            torch.save({
                'epoch'            : epoch,
                'model_state_dict' : model.state_dict(),
                'optimizer_state'  : optimizer.state_dict(),
                'val_acc'          : best_val_acc,
                'val_loss'         : best_val_loss,
                'class_names'      : CLASS_NAMES,
            }, path)
            print(f"  *** Best model saved  val_acc={best_val_acc:.4f} ***\n")

        # ── 9f. Periodic checkpoint ──
        if epoch % CONFIG['save_every'] == 0:
            path = os.path.join(CONFIG['checkpoint_dir'],
                                f'epoch_{epoch:03d}.pth')
            torch.save({
                'epoch'           : epoch,
                'model_state_dict': model.state_dict(),
                'val_acc'         : avg_val_acc,
            }, path)

    print(f"\n[Train] Done!  Best val accuracy: {best_val_acc:.4f}")


if __name__ == '__main__':
    train()
    