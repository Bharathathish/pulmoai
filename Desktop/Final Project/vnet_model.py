# =============================================================================
# FILE: vnet_model.py
# PURPOSE: V-Net adapted for 2D chest X-ray classification (5 lung diseases)
#
# Your dataset has 5 classes:
#   0 - Bacterial_Pneumonia
#   1 - Corona_Virus_Disease
#   2 - Normal
#   3 - Tuberculosis
#   4 - Viral_Pneumonia
#
# ARCHITECTURE NOTE:
#   Original V-Net was designed for 3D volumetric segmentation.
#   Here we adapt it to 2D classification by:
#     - Using Conv2d instead of Conv3dpython --version
#     - Replacing the segmentation head with a Global Average Pooling + FC head
#     - Keeping the encoder (contracting path) + bottleneck for feature learning
# =============================================================================

import torch                    # Core PyTorch
import torch.nn as nn           # Neural network modules
import torch.nn.functional as F # Functional utilities


# =============================================================================
# BLOCK 1: ResidualBlock2D
# Core building block — stacks 2D convolutions with a residual connection.
# =============================================================================

class ResidualBlock2D(nn.Module):
    """
    2D Residual Convolutional Block.

    Structure:
        Input → [Conv2d(5×5) → BN → PReLU] × num_convs → (+shortcut) → Output

    The shortcut (residual) adds the input back to the output, which:
      - Helps gradients flow during backpropagation
      - Lets the network learn residuals (differences) instead of full mappings
      - Leads to faster convergence and better accuracy

    Args:
        in_channels  : Number of input feature maps
        out_channels : Number of output feature maps
        num_convs    : How many Conv2d layers to stack
    """

    def __init__(self, in_channels, out_channels, num_convs):
        super(ResidualBlock2D, self).__init__()

        layers = []   # Accumulate conv layers here

        for i in range(num_convs):
            # First conv takes in_channels; rest take out_channels
            c_in = in_channels if i == 0 else out_channels

            # Conv2d with 5×5 kernel and padding=2 → keeps spatial size same
            layers.append(nn.Conv2d(c_in, out_channels,
                                    kernel_size=5, padding=2))
            layers.append(nn.BatchNorm2d(out_channels))  # Normalize activations
            layers.append(nn.PReLU(out_channels))         # Learnable activation

        self.conv_block = nn.Sequential(*layers)

        # If in_channels != out_channels, we need to project input for the add
        self.projection = (
            nn.Conv2d(in_channels, out_channels, kernel_size=1)
            if in_channels != out_channels
            else None
        )

    def forward(self, x):
        out      = self.conv_block(x)                            # Main path
        shortcut = self.projection(x) if self.projection else x  # Shortcut
        return out + shortcut                                     # Residual add


# =============================================================================
# BLOCK 2: EncoderStage
# Downsamples the feature map by 2× then applies a ResidualBlock2D.
# =============================================================================

class EncoderStage(nn.Module):
    """
    Encoder stage for V-Net.

    Steps:
      1. Strided Conv2d (stride=2)  → halves H and W
      2. ResidualBlock2D            → deeper feature extraction

    Args:
        in_channels  : Input channels
        out_channels : Output channels after downsampling
        num_convs    : Number of conv layers in the residual block
    """

    def __init__(self, in_channels, out_channels, num_convs):
        super(EncoderStage, self).__init__()

        # stride=2 halves the spatial resolution H×W → H/2 × W/2
        self.downsample = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=2, stride=2),
            nn.BatchNorm2d(out_channels),
            nn.PReLU(out_channels)
        )

        # Residual feature extraction at the downsampled resolution
        self.res_block = ResidualBlock2D(out_channels, out_channels, num_convs)

    def forward(self, x):
        x = self.downsample(x)    # Spatial: H×W → H/2×W/2
        x = self.res_block(x)    # Feature learning
        return x


# =============================================================================
# FULL MODEL: VNet2DClassifier
# Encoder path → Global Average Pooling → Fully Connected → 5-class output
# =============================================================================

class VNet2DClassifier(nn.Module):
    """
    V-Net based 2D classifier for 5-class lung disease detection from chest X-rays.

    Architecture:
        Input [B, 1, 224, 224]
            ↓ ResidualBlock (no downsample)
        [B, 16, 224, 224]
            ↓ EncoderStage (stride-2)
        [B, 32, 112, 112]
            ↓ EncoderStage (stride-2)
        [B, 64,  56,  56]
            ↓ EncoderStage (stride-2)
        [B, 128, 28,  28]
            ↓ EncoderStage (stride-2)
        [B, 256, 14,  14]
            ↓ EncoderStage (stride-2)
        [B, 512,  7,   7]
            ↓ Global Average Pooling
        [B, 512]
            ↓ Dropout + FC
        [B, 5]   ← logits for 5 classes

    Args:
        in_channels  : Input image channels (1 = grayscale, 3 = RGB)
        num_classes  : Number of disease classes (5 for your dataset)
        dropout_rate : Dropout probability before the final FC layer
    """

    def __init__(self, in_channels=1, num_classes=5, dropout_rate=0.5):
        super(VNet2DClassifier, self).__init__()

        # ── STAGE 0: Initial feature extraction (no spatial reduction) ──
        # Input: [B, in_channels, H, W]
        self.stage0 = ResidualBlock2D(in_channels, 16, num_convs=1)
        # Output: [B, 16, 224, 224]

        # ── ENCODER STAGES (each halves H and W) ──
        self.stage1 = EncoderStage(16,  32,  num_convs=2)
        # Output: [B, 32, 112, 112]

        self.stage2 = EncoderStage(32,  64,  num_convs=2)
        # Output: [B, 64, 56, 56]

        self.stage3 = EncoderStage(64,  128, num_convs=3)
        # Output: [B, 128, 28, 28]

        self.stage4 = EncoderStage(128, 256, num_convs=3)
        # Output: [B, 256, 14, 14]

        self.stage5 = EncoderStage(256, 512, num_convs=3)
        # Output: [B, 512, 7, 7]

        # ── GLOBAL AVERAGE POOLING ──
        # Collapses H×W spatial dimensions into a single value per channel
        # [B, 512, 7, 7] → [B, 512, 1, 1] → squeeze → [B, 512]
        self.global_avg_pool = nn.AdaptiveAvgPool2d(1)

        # ── CLASSIFIER HEAD ──
        self.classifier = nn.Sequential(
            nn.Dropout(p=dropout_rate),      # Regularization: randomly zero out neurons
            nn.Linear(512, 256),             # FC: 512 → 256
            nn.ReLU(),                       # Non-linearity
            nn.Dropout(p=dropout_rate / 2),  # Light dropout before final layer
            nn.Linear(256, num_classes)      # FC: 256 → 5 class scores
        )

        # ── WEIGHT INITIALIZATION ──
        # Proper init helps the model converge faster and more stably
        self._initialize_weights()

    def _initialize_weights(self):
        """
        Initialize conv layers with Kaiming (He) initialization
        and bias/BN layers to standard values.
        """
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                # Kaiming init: designed for ReLU-like activations
                nn.init.kaiming_normal_(m.weight, mode='fan_out',
                                        nonlinearity='relu')
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)   # Zero bias

            elif isinstance(m, nn.BatchNorm2d):
                nn.init.constant_(m.weight, 1)     # Scale = 1
                nn.init.constant_(m.bias, 0)       # Shift = 0

            elif isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, 0, 0.01) # Small random weights
                nn.init.constant_(m.bias, 0)

    def forward(self, x):
        """
        Forward pass through V-Net classifier.

        Args:
            x (torch.Tensor): Input images [B, C, H, W]

        Returns:
            torch.Tensor: Class logits [B, num_classes]
                          Apply softmax externally for probabilities.
        """
        # ── ENCODER: extract hierarchical features ──
        x = self.stage0(x)   # [B, 16,  224, 224]
        x = self.stage1(x)   # [B, 32,  112, 112]
        x = self.stage2(x)   # [B, 64,   56,  56]
        x = self.stage3(x)   # [B, 128,  28,  28]
        x = self.stage4(x)   # [B, 256,  14,  14]
        x = self.stage5(x)   # [B, 512,   7,   7]

        # ── GLOBAL AVERAGE POOLING ──
        x = self.global_avg_pool(x)   # [B, 512, 1, 1]
        x = x.squeeze(-1).squeeze(-1) # [B, 512]  — remove spatial dims

        # ── CLASSIFIER ──
        x = self.classifier(x)        # [B, num_classes]

        return x   # Raw logits (no softmax — CrossEntropyLoss handles that)