"""
ai_pipeline/vision/face_gate_params.py — κοινές παράμετροι του face gate για server και browser, από το
face_gate_params.json (ΜΙΑ πηγή: μοντέλο, pins, κατώφλι, δεύτερη κλίμακα). Ο browser διαβάζει το ίδιο αρχείο στο build
(frontend/src/ml/faceGate.ts, vite.config.ts). Χωρίς βαριά imports: το χρησιμοποιεί και το app/config.py.
"""
import json
from pathlib import Path

PARAMS_FILE = Path(__file__).with_name("face_gate_params.json")
PARAMS: dict = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
