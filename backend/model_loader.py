import torch
import torch.nn as nn
from torchvision import models

class_names = ['glioma', 'meningioma', 'notumor', 'pituitary']

def load_model(model_path, device):
    model = models.resnet50(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(class_names))

    model.load_state_dict(torch.load(model_path, map_location=device))
    model.to(device)
    model.eval()

    return model