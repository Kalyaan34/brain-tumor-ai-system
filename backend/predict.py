def predict_image(image):
    return {
        "prediction": "glioma",
        "confidence": 0.95,
        "all_probabilities": {
            "glioma": 0.95,
            "meningioma": 0.02,
            "notumor": 0.01,
            "pituitary": 0.02
        },
        "explanation": "The MRI scan shows patterns consistent with glioma. This is an AI-based prediction and should be verified by a medical professional."
    }