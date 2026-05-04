# ==============================
# IMPORTS
# ==============================
import torch
import numpy as np
import cv2
from torchvision import transforms
from PIL import Image, ImageDraw
import io
import base64

from model_loader import load_model

# ==============================
# CONFIG
# ==============================
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

class_names = ['glioma', 'meningioma', 'notumor', 'pituitary']

# 🔥 MUST MATCH TRAINING
transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.5]*3, [0.5]*3)
])

# ==============================
# LOAD MODEL (PyTorch ONLY)
# ==============================
brain_model = load_model("models/brain_model_final.pth", device)
brain_model.eval()  # 🔥 IMPORTANT

# ==============================
# GRADCAM CLASS
# ==============================
class GradCAM:
    def __init__(self, model, target_layer):
        self.model = model
        self.target_layer = target_layer
        self.gradients = None
        self.activations = None
        self._register_hooks()

    def _register_hooks(self):
        def forward_hook(module, input, output):
            self.activations = output.detach()

        def backward_hook(module, grad_input, grad_output):
            self.gradients = grad_output[0].detach()

        self.target_layer.register_forward_hook(forward_hook)
        self.target_layer.register_full_backward_hook(backward_hook)

    def generate(self, input_tensor):
        self.model.zero_grad()

        output = self.model(input_tensor)
        probs = torch.softmax(output, dim=1)[0]

        class_idx = torch.argmax(probs).item()
        loss = output[0, class_idx]

        loss.backward()

        gradients = self.gradients[0]
        activations = self.activations[0]

        weights = gradients.mean(dim=(1, 2))

        cam = torch.zeros(activations.shape[1:], device=device)

        for i, w in enumerate(weights):
            cam += w * activations[i]

        cam = torch.relu(cam)
        cam = cam.cpu().numpy()

        cam = cv2.resize(cam, (224, 224))

        if cam.max() != cam.min():
            cam = (cam - cam.min()) / (cam.max() - cam.min())

        return cam, class_idx, probs


# ==============================
# INIT GRADCAM (ONCE ONLY)
# ==============================
target_layer = brain_model.layer4[-1]   # 🔥 correct for ResNet50
gradcam = GradCAM(brain_model, target_layer)


# ==============================
# HEATMAP OVERLAY
# ==============================
def apply_heatmap(image, cam, label, confidence):
    original = np.array(image.resize((224, 224)))

    if len(original.shape) == 2:
        original = cv2.cvtColor(original, cv2.COLOR_GRAY2RGB)

    heatmap = cv2.applyColorMap(np.uint8(255 * cam), cv2.COLORMAP_JET)
    overlay = cv2.addWeighted(original, 0.6, heatmap, 0.4, 0)

    pil_img = Image.fromarray(overlay)
    draw = ImageDraw.Draw(pil_img)

    draw.rectangle([0, 0, 224, 36], fill=(0, 0, 0))
    draw.text(
        (8, 8),
        f"{label} ({confidence:.2f})",
        fill=(255, 255, 255)
    )

    return np.array(pil_img)


# ==============================
# MAIN FUNCTION
# ==============================
def generate_gradcam_brain(image_bytes: bytes):
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    input_tensor = transform(image).unsqueeze(0).to(device)
    input_tensor.requires_grad_(True)

    cam, pred_class, probs = gradcam.generate(input_tensor)

    label = class_names[pred_class]
    confidence = probs[pred_class].item()   # 🔥 keep consistent (0–1)

    # Only highlight tumor
    if label != "notumor":
        overlay = apply_heatmap(image, cam, label, confidence)
    else:
        overlay = np.array(image.resize((224, 224)))

    _, buffer = cv2.imencode('.jpg', cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR))
    heatmap_base64 = base64.b64encode(buffer).decode("utf-8")

    return {
        "heatmap": heatmap_base64,
        "predicted_class": label,
        "confidence": confidence
    }