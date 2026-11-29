import os

# Πριν από κάθε άλλο import της εφαρμογής: καμία τηλεμετρία του onnxruntime (βλ. ai_pipeline/vision/content_filter.py).
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
