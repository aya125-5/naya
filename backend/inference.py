import json, time, uuid
from pathlib import Path
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F
from PIL import Image, ImageOps
from torchvision import transforms
from torchvision.models import efficientnet_b0

REGION_NAMES = ['top-left','top-center','top-right','middle-left','center','middle-right','bottom-left','bottom-center','bottom-right']
LIMITATIONS = [
    'Grad-CAM shows model attention, not pixel-level proof of manipulation.',
    'Scores are calibrated on the OpenForensics validation set only; real-world images (heavy compression, AI-generated or edited bodies, screenshots) may behave differently.',
    'Only faces detected automatically are analyzed (up to the configured maximum). A manipulated body or background with an untouched face may not be detected.',
    'A Real/likely_real result does NOT mean the image is safe or that no abuse occurred. This is a screening aid, not forensic certification.',
]

def _jet(x):
    r = np.clip(1.5 - np.abs(4 * x - 3), 0, 1); g = np.clip(1.5 - np.abs(4 * x - 2), 0, 1); b = np.clip(1.5 - np.abs(4 * x - 1), 0, 1)
    return (np.stack([r, g, b], -1) * 255).astype(np.uint8)

def square_pad(im, size):
    w, h = im.size; side = max(w, h)
    canvas = Image.new('RGB', (side, side), (0, 0, 0))
    canvas.paste(im, ((side - w) // 2, (side - h) // 2))
    return canvas.resize((size, size), Image.Resampling.BILINEAR)

class TruthLensPredictor:
    def __init__(self, model_dir, device=None, max_faces=5):
        model_dir = Path(model_dir)
        self.cfg = json.loads((model_dir / 'model_config.json').read_text())
        self.device = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        m = efficientnet_b0(weights=None)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, 2)
        ck = torch.load(model_dir / self.cfg['checkpoint'], map_location='cpu')
        m.load_state_dict(ck['model_state_dict'])
        self.model = m.to(self.device).eval()
        self.size = int(self.cfg['image_size']); self.T = float(self.cfg['temperature'])
        self.margin = float(self.cfg['margin']); self.bands = self.cfg['bands']; self.max_faces = max_faces
        self.tf = transforms.Compose([transforms.ToTensor(),
                                      transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
        self.detector_name = None
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision
            opts = vision.FaceDetectorOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(model_dir / 'blaze_face_short_range.tflite')),
                min_detection_confidence=0.5)
            self.mp_det, self.mp_lib = vision.FaceDetector.create_from_options(opts), mp
            self.detector_name = 'mediapipe_tasks'
        except Exception:
            try:
                self.haar = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
                assert not self.haar.empty(); self.detector_name = 'haar'
            except Exception as e:
                raise RuntimeError('No face detector available: put blaze_face_short_range.tflite in the model folder.') from e

    def detect_faces(self, pil):
        rgb = np.ascontiguousarray(np.array(pil)); H, W = rgb.shape[:2]; boxes = []
        if self.detector_name == 'mediapipe_tasks':
            img = self.mp_lib.Image(image_format=self.mp_lib.ImageFormat.SRGB, data=rgb)
            for d in self.mp_det.detect(img).detections:
                b = d.bounding_box
                boxes.append((int(b.origin_x), int(b.origin_y), int(b.width), int(b.height)))
        else:
            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            boxes = [tuple(map(int, b)) for b in self.haar.detectMultiScale(gray, 1.1, 5, minSize=(40, 40))]
        out = []
        for x, y, w, h in boxes:
            if w < 24 or h < 24: continue
            x1 = max(0, int(x - self.margin * w)); y1 = max(0, int(y - self.margin * h))
            x2 = min(W, int(x + (1 + self.margin) * w)); y2 = min(H, int(y + (1 + self.margin) * h))
            if x2 > x1 and y2 > y1: out.append((x1, y1, x2, y2))
        out.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)
        return out[:self.max_faces]

    def _gradcam(self, tensor):
        acts = []
        hook = self.model.features[-1].register_forward_hook(lambda m, i, o: acts.append(o))
        with torch.enable_grad():
            logits = self.model(tensor)
            hook.remove()
            idx = int(logits.argmax(1).item())
            grads = torch.autograd.grad(logits[0, idx], acts[0])[0]
        w = grads.mean(dim=(2, 3), keepdim=True)
        cam = (w * acts[0]).sum(1, keepdim=True).relu()
        cam = F.interpolate(cam, size=(self.size, self.size), mode='bilinear', align_corners=False)[0, 0].detach().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return cam, logits.detach().cpu()

    @staticmethod
    def _regions(cam):
        h, w = cam.shape; vals = []
        for r in range(3):
            for c in range(3):
                vals.append(float(cam[r*h//3:(r+1)*h//3, c*w//3:(c+1)*w//3].mean()))
        vals = np.array(vals); vals = vals / (vals.sum() + 1e-8)
        return sorted([{'region': n, 'relative_activation': float(v)} for n, v in zip(REGION_NAMES, vals)],
                      key=lambda z: z['relative_activation'], reverse=True)

    def _verdict(self, fake):
        if fake >= self.bands['fake_min']: return 'likely_fake'
        if fake <= self.bands['real_max']: return 'likely_real'
        return 'inconclusive'

    def analyze(self, image, out_dir=None):
        src_name = None
        if not isinstance(image, Image.Image):
            src_name = Path(image).name; image = Image.open(image)
        image = ImageOps.exif_transpose(image).convert('RGB')
        out_dir = Path(out_dir) if out_dir else None
        if out_dir: out_dir.mkdir(parents=True, exist_ok=True)
        faces = []
        for k, box in enumerate(self.detect_faces(image)):
            crop = image.crop(box); padded = square_pad(crop, self.size)
            x = self.tf(padded).unsqueeze(0).to(self.device)
            cam, logits = self._gradcam(x)
            p = torch.softmax(logits / self.T, 1)[0].numpy()
            real, fake = float(p[0]), float(p[1]); verdict = self._verdict(fake)
            regs = self._regions(cam)
            top = ', '.join(f"{r['region']} ({r['relative_activation']:.0%})" for r in regs[:3])
            text = {'likely_fake': 'The model gave this face a HIGH manipulation score',
                    'likely_real': 'The model gave this face a LOW manipulation score',
                    'inconclusive': 'The model could not decide clearly for this face'}[verdict]
            expl = (f'{text} (fake {fake:.1%}, real {real:.1%}; calibrated on OpenForensics validation data). '
                    f'Its attention was strongest in: {top}. This shows where the model looked, '
                    'not proof of which pixels were edited or how.')
            files = {}
            if out_dir:
                heat = _jet(cam).astype(np.float32)
                over = (0.55 * np.array(padded).astype(np.float32) + 0.45 * heat).clip(0, 255).astype(np.uint8)
                for nm, arr in [('face', np.array(padded)), ('overlay', over), ('heatmap', heat.astype(np.uint8))]:
                    fp = out_dir / f'face{k}_{nm}.png'; Image.fromarray(arr).save(fp); files[nm] = fp.name
            faces.append({'face_index': k, 'bbox_xyxy': list(box), 'real_score': real, 'fake_score': fake,
                          'verdict': verdict, 'gradcam_top_regions': regs[:3], 'explanation': expl, 'files': files})
        if not faces: overall = 'no_face_detected'
        elif any(f['verdict'] == 'likely_fake' for f in faces): overall = 'likely_fake'
        elif any(f['verdict'] == 'inconclusive' for f in faces): overall = 'inconclusive'
        else: overall = 'likely_real'
        result = {'analysis_id': uuid.uuid4().hex[:12], 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S'),
                  'model_version': self.cfg['model_name'] + '-' + self.cfg.get('train_mode', 'na'),
                  'source_filename': src_name, 'image_size': list(image.size), 'face_detector': self.detector_name,
                  'faces_analyzed': len(faces), 'overall_verdict': overall,
                  'max_fake_score': max([f['fake_score'] for f in faces], default=None),
                  'faces': faces, 'limitations': LIMITATIONS}
        if overall == 'no_face_detected':
            result['note'] = 'No clear face found. The model cannot assess this image. This does not mean the image is authentic.'
        if out_dir: (out_dir / 'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        return result
