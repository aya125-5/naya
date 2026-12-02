# TruthLens ML artifacts

model/
- truthlens_efficientnet_b0.pth : weights (+ temperature)
- model_config.json : preprocessing, temperature, verdict bands
- inference.py : TruthLensPredictor (the exact code tested in the notebook)
- requirements.txt

Usage (Backend):
    from inference import TruthLensPredictor
    p = TruthLensPredictor('model/')               # loads once at startup
    result = p.analyze('/path/img.jpg', out_dir='/tmp/analysis_123')   # dict + result.json + face/overlay PNGs
    # send result.json to the Agent together with RAG passages from the recommendations files

Notes
- overall_verdict: likely_fake | likely_real | inconclusive | no_face_detected
- Run inference on CPU is fine (EfficientNet-B0); GPU optional.
- Do NOT store users' uploaded images longer than needed; delete after analysis.
- Grad-CAM is attention only. Scores calibrated on OpenForensics val only.
- Dataset images are not included (CC BY-NC-SA 4.0, non-commercial).
