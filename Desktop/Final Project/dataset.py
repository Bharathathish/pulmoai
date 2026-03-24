# =============================================================================
# FILE: dataset.py
# PURPOSE: Load chest X-ray images from train/val/test class subfolders
#
# YOUR DATASET STRUCTURE:
#   lung dataset/
#   ├── train/
#   │   ├── Bacterial_Pneumonia/    <- .jpg/.png images directly inside
#   │   ├── Viral_Pneumonia/
#   │   ├── Tuberculosis/
#   │   ├── Normal/
#   │   └── Corona_Virus_Disease/
#   ├── val/   (same subfolders)
#   └── test/  (same subfolders)
# =============================================================================

import os
from PIL import Image
import torch
from torch.utils.data import Dataset
from torchvision import transforms


# =============================================================================
# CLASS MAPPING — folder name to integer index
# =============================================================================

CLASS_NAMES = [
    'Bacterial_Pneumonia',   # 0
    'Corona_Virus_Disease',  # 1
    'Normal',                # 2
    'Tuberculosis',          # 3
    'Viral_Pneumonia',       # 4
]

CLASS_TO_IDX = {name: idx for idx, name in enumerate(CLASS_NAMES)}


# =============================================================================
# HELPER: debug folder structure
# =============================================================================

def debug_dataset_structure(root_dir):
    """Print exactly what folders/files exist — helps fix path errors."""
    print(f"\n[DEBUG] Scanning: {root_dir}")
    if not os.path.exists(root_dir):
        print(f"  ERROR: Does not exist!")
        return
    for split in ['train', 'val', 'test']:
        split_dir = os.path.join(root_dir, split)
        if not os.path.exists(split_dir):
            print(f"  MISSING: {split_dir}")
            continue
        print(f"\n  {split}/")
        try:
            for item in sorted(os.listdir(split_dir)):
                item_path = os.path.join(split_dir, item)
                if os.path.isdir(item_path):
                    imgs = [f for f in os.listdir(item_path)
                            if f.lower().endswith(('.jpg','.jpeg','.png','.bmp'))]
                    print(f"    {item}/  ->  {len(imgs)} images")
                else:
                    print(f"    {item}  (file)")
        except Exception as e:
            print(f"  Error reading {split_dir}: {e}")


# =============================================================================
# TRANSFORMS
# =============================================================================

def get_transforms(split, image_size=224):
    """Return image preprocessing pipeline for train / val / test."""

    mean = [0.485]
    std  = [0.229]

    if split == 'train':
        return transforms.Compose([
            transforms.Resize((image_size + 20, image_size + 20)),
            transforms.RandomCrop(image_size),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=10),
            transforms.ColorJitter(brightness=0.2, contrast=0.2),
            transforms.Grayscale(num_output_channels=1),
            transforms.ToTensor(),
            transforms.Normalize(mean=mean, std=std),
        ])
    else:
        return transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.Grayscale(num_output_channels=1),
            transforms.ToTensor(),
            transforms.Normalize(mean=mean, std=std),
        ])


# =============================================================================
# DATASET CLASS
# =============================================================================

class LungDiseaseDataset(Dataset):
    """
    Loads chest X-ray images from class-named subfolders.

    Usage:
        train_ds = LungDiseaseDataset(
            root_dir = r"C:\\Users\\91709\\Downloads\\lung dataset",
            split    = 'train'
        )
    """

    IMG_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')

    def __init__(self, root_dir, split='train', image_size=224):
        super(LungDiseaseDataset, self).__init__()

        self.split     = split
        self.transform = get_transforms(split, image_size)
        self.samples   = []   # list of (image_path, label_int)

        # Build path to this split folder
        split_dir = os.path.join(root_dir, split)

        # --- Validate split folder exists ---
        if not os.path.exists(split_dir):
            debug_dataset_structure(root_dir)
            raise FileNotFoundError(
                f"\n[ERROR] Split folder not found: {split_dir}"
                f"\nMake sure 'data_root' in train.py points to the folder"
                f"\nthat CONTAINS train/, val/, test/ subfolders."
            )

        # --- Find all subfolders in this split ---
        all_folders = sorted([
            d for d in os.listdir(split_dir)
            if os.path.isdir(os.path.join(split_dir, d))
        ])

        print(f"\n[Dataset] split='{split}' folder: {split_dir}")
        print(f"[Dataset] Subfolders found: {all_folders}")

        if not all_folders:
            debug_dataset_structure(root_dir)
            raise ValueError(f"No subfolders found in {split_dir}")

        # --- Match found folders to class labels ---
        # Case-insensitive matching against CLASS_NAMES
        for folder in all_folders:
            label = None

            # Try exact match first
            if folder in CLASS_TO_IDX:
                label = CLASS_TO_IDX[folder]
            else:
                # Try case-insensitive match
                for name, idx in CLASS_TO_IDX.items():
                    if folder.lower() == name.lower():
                        label = idx
                        break

            # If still no match, auto-assign by position
            if label is None:
                label = all_folders.index(folder)
                print(f"  [Warning] '{folder}' not in CLASS_NAMES, "
                      f"auto-assigned label={label}")

            # Collect all images from this folder
            class_dir  = os.path.join(split_dir, folder)
            img_files  = [
                f for f in os.listdir(class_dir)
                if f.lower().endswith(self.IMG_EXTENSIONS)
            ]

            print(f"  {folder}/  ->  label={label}, {len(img_files)} images")

            for fname in img_files:
                self.samples.append((os.path.join(class_dir, fname), label))

        # --- Final check ---
        if len(self.samples) == 0:
            debug_dataset_structure(root_dir)
            raise ValueError(
                f"\n[ERROR] 0 images found in {split_dir}!"
                f"\nMake sure images are inside the class subfolders"
                f"\nand are .jpg / .jpeg / .png files."
            )

        print(f"[Dataset] Total: {len(self.samples)} images\n")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, label = self.samples[idx]

        # Load image, convert to RGB first (handles palette/RGBA formats)
        image = Image.open(img_path).convert('RGB')

        # Apply transforms (resize, augment, normalize, convert to grayscale)
        image = self.transform(image)   # -> tensor [1, H, W]

        return image, torch.tensor(label, dtype=torch.long)