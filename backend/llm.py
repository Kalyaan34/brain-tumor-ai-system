import requests

OLLAMA_URL = "http://host.docker.internal:11434/api/generate"
MODEL = "tinyllama:latest"

def generate_explanation(prediction_result):
    prediction = prediction_result["prediction"]
    confidence = prediction_result["confidence"]
    probs = prediction_result["all_probabilities"]

    prompt = f"""
You are a medical AI assistant.

A brain MRI was analyzed.

Prediction: {prediction}
Confidence: {confidence:.2f}

Class probabilities:
{probs}

Explain:
1. What this condition means
2. How serious it is
3. Whether the prediction is reliable
4. Keep it simple for a patient

If prediction is "uncertain", clearly say that the model is unsure.

DO NOT give definitive diagnosis. Be cautious.
"""

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False
        },
        timeout=60
    )

    return response.json()["response"]