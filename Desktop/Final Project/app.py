# =============================================================================
# FILE: app.py  — with interactive clinical-futuristic home page UI
# =============================================================================

import os
import io
import torch
from PIL import Image
from flask import Flask, request, jsonify, render_template_string, send_file
from flask_login import LoginManager, current_user

from database      import db, User, Diagnosis
from auth          import auth_bp
from dashboard     import dashboard_bp
from chatbot       import chatbot_bp
from doctor_finder import doctor_bp
from vnet_model    import VNet2DClassifier
from dataset       import get_transforms, CLASS_NAMES
from pdf_report    import generate_pdf_report
from gradcam       import generate_gradcam_safe

# =============================================================================
# CONFIG
# =============================================================================

CHECKPOINT    = './checkpoints/best_model.pth'
IN_CHANNELS   = 1
NUM_CLASSES   = 5
IMAGE_SIZE    = 224
DEVICE        = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
DISPLAY_NAMES = [n.replace('_', ' ') for n in CLASS_NAMES]
CLASS_COLORS  = ['#e74c3c', '#e67e22', '#27ae60', '#8e44ad', '#2980b9']

# =============================================================================
# FLASK APP SETUP
# =============================================================================

app = Flask(__name__)
app.secret_key = 'lung-detector-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI']        = 'sqlite:///lung_detector.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH']             = 16 * 1024 * 1024

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(chatbot_bp)
app.register_blueprint(doctor_bp)

with app.app_context():
    db.create_all()
    print("[DB] Tables created / verified OK")

# =============================================================================
# LOAD MODEL
# =============================================================================

model = VNet2DClassifier(in_channels=IN_CHANNELS, num_classes=NUM_CLASSES,
                         dropout_rate=0.0).to(DEVICE)

if os.path.exists(CHECKPOINT):
    ckpt = torch.load(CHECKPOINT, map_location=DEVICE)
    model.load_state_dict(ckpt['model_state_dict'])
    print(f"[App] Model loaded | epoch={ckpt['epoch']} | val_acc={ckpt['val_acc']:.4f}")
else:
    print(f"[App] WARNING: No checkpoint found at {CHECKPOINT}")

model.eval()
transform = get_transforms('test', IMAGE_SIZE)

def predict_image(pil_image):
    t = transform(pil_image.convert('RGB')).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        probs    = torch.softmax(model(t), dim=1)[0]
        pred_idx = torch.argmax(probs).item()
        conf     = probs[pred_idx].item()
    return {
        'predicted_class': CLASS_NAMES[pred_idx],
        'display_name'   : DISPLAY_NAMES[pred_idx],
        'confidence'     : round(conf * 100, 2),
        'probabilities'  : [round(p * 100, 2) for p in probs.cpu().numpy().tolist()],
        'display_names'  : DISPLAY_NAMES,
        'class_colors'   : CLASS_COLORS,
        'pred_idx'       : pred_idx,
    }

# =============================================================================
# HOME PAGE HTML — Clinical Futuristic UI
# =============================================================================

HOME_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PulmoAI — Lung Disease Detector</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=JetBrains+Mono:wght@300;400;500&display=swap" rel="stylesheet">
<style>
/* ═══════════════════════════════════════
   RESET + TOKENS
═══════════════════════════════════════ */
*{box-sizing:border-box;margin:0;padding:0}
:root{
  --ink:#08111e;
  --ink2:#0d1a2b;
  --surface:#0f1f30;
  --surface2:#142333;
  --panel:#162840;
  --border:rgba(0,200,255,0.1);
  --border2:rgba(0,200,255,0.2);
  --cyan:#00c8ff;
  --cyan2:#00e5ff;
  --green:#00ff88;
  --amber:#ffb300;
  --red:#ff3b5c;
  --purple:#b06cff;
  --text:#c8e6f5;
  --text2:#7aafc8;
  --text3:#3d6880;
  --mono:'JetBrains Mono',monospace;
  --sans:'Syne',sans-serif;
}
html{scroll-behavior:smooth}
body{background:var(--ink);color:var(--text);font-family:var(--sans);
     font-size:15px;min-height:100vh;overflow-x:hidden}

/* ═══════════════════════════════════════
   ANIMATED BACKGROUND CANVAS
═══════════════════════════════════════ */
#bg-canvas{position:fixed;inset:0;z-index:0;pointer-events:none;opacity:0.6}

/* ═══════════════════════════════════════
   SCANLINE OVERLAY
═══════════════════════════════════════ */
body::after{
  content:'';position:fixed;inset:0;z-index:1;pointer-events:none;
  background:repeating-linear-gradient(
    0deg,transparent,transparent 2px,
    rgba(0,0,0,0.03) 2px,rgba(0,0,0,0.03) 4px
  );
}

/* ═══════════════════════════════════════
   NAV
═══════════════════════════════════════ */
nav{
  position:fixed;top:0;left:0;right:0;z-index:100;
  display:flex;align-items:center;justify-content:space-between;
  padding:16px 40px;
  background:rgba(8,17,30,0.85);
  backdrop-filter:blur(20px);
  border-bottom:1px solid var(--border);
}
.nav-logo{
  display:flex;align-items:center;gap:10px;
  font-size:18px;font-weight:800;letter-spacing:-0.5px;color:#fff;
  text-decoration:none;
}
.nav-logo .logo-icon{
  width:32px;height:32px;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  border-radius:8px;display:flex;align-items:center;
  justify-content:center;font-size:16px;
  box-shadow:0 0 20px rgba(0,200,255,0.4);
}
.nav-logo span{background:linear-gradient(90deg,var(--cyan),var(--purple));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}
.nav-links{display:flex;align-items:center;gap:6px}
.nav-link{
  font-size:12px;font-weight:500;letter-spacing:0.5px;
  color:var(--text2);text-decoration:none;
  padding:7px 14px;border:1px solid transparent;
  border-radius:8px;transition:all .2s;
}
.nav-link:hover{color:var(--cyan);border-color:var(--border2);
  background:rgba(0,200,255,0.05)}
.nav-link.cta{
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  color:#08111e;font-weight:700;border:none;
  box-shadow:0 0 20px rgba(0,200,255,0.3);
}
.nav-link.cta:hover{opacity:0.9;transform:translateY(-1px);
  box-shadow:0 0 30px rgba(0,200,255,0.5)}

/* ═══════════════════════════════════════
   HERO SECTION
═══════════════════════════════════════ */
.hero{
  position:relative;z-index:10;
  min-height:100vh;display:flex;
  flex-direction:column;align-items:center;justify-content:center;
  padding:120px 40px 60px;text-align:center;
}
.hero-eyebrow{
  display:inline-flex;align-items:center;gap:8px;
  font-family:var(--mono);font-size:11px;font-weight:500;
  letter-spacing:3px;text-transform:uppercase;
  color:var(--cyan);padding:6px 16px;
  border:1px solid rgba(0,200,255,0.3);border-radius:20px;
  background:rgba(0,200,255,0.05);margin-bottom:28px;
  animation:fadeSlideUp 0.6s ease both;
}
.hero-eyebrow .pulse{
  width:6px;height:6px;border-radius:50%;background:var(--cyan);
  box-shadow:0 0 8px var(--cyan);animation:pulse 1.5s infinite;
}
@keyframes pulse{0%,100%{opacity:1;transform:scale(1)}50%{opacity:0.4;transform:scale(0.7)}}

.hero-title{
  font-size:clamp(42px,7vw,88px);font-weight:800;
  line-height:1.0;letter-spacing:-3px;margin-bottom:24px;
  animation:fadeSlideUp 0.6s 0.1s ease both;
}
.hero-title .line1{display:block;color:#fff}
.hero-title .line2{
  display:block;
  background:linear-gradient(90deg,var(--cyan) 0%,var(--purple) 50%,var(--green) 100%);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
  background-size:200% auto;animation:gradShift 4s linear infinite;
}
@keyframes gradShift{to{background-position:200% center}}

.hero-sub{
  font-size:16px;font-weight:400;color:var(--text2);
  max-width:540px;line-height:1.7;margin:0 auto 44px;
  animation:fadeSlideUp 0.6s 0.2s ease both;
}
.hero-sub strong{color:var(--cyan)}

@keyframes fadeSlideUp{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:translateY(0)}}

/* DISEASE CARDS (hero) */
.hero-diseases{
  display:flex;gap:10px;flex-wrap:wrap;justify-content:center;
  margin-bottom:52px;animation:fadeSlideUp 0.6s 0.3s ease both;
}
.dis-card{
  display:flex;align-items:center;gap:9px;
  padding:10px 18px;border-radius:14px;border:1px solid;
  cursor:default;transition:all .3s;backdrop-filter:blur(10px);
  position:relative;overflow:hidden;
}
.dis-card:hover{transform:translateY(-4px);box-shadow:0 12px 30px rgba(0,0,0,.4)}
.dis-card .dc-dot{
  width:8px;height:8px;border-radius:50%;flex-shrink:0;
  animation:dcPulse 2s infinite;
}
@keyframes dcPulse{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.45;transform:scale(.7)}}
.dis-card .dc-name{
  font-family:var(--mono);font-size:11px;font-weight:500;
  letter-spacing:1px;text-transform:uppercase;
}
/* FLOATING MEDBOT CHAT */
#medbot-fab{
  position:fixed;bottom:28px;right:28px;z-index:9999;
  display:flex;flex-direction:column;align-items:flex-end;gap:10px;
}
#medbot-window{
  width:340px;
  background:var(--panel);
  border:1px solid var(--border2);
  border-radius:18px;
  box-shadow:0 16px 48px rgba(0,0,0,.6);
  display:none;flex-direction:column;overflow:hidden;
  animation:mbPop .3s cubic-bezier(.34,1.56,.64,1) both;
  max-height:520px;
}
@keyframes mbPop{from{opacity:0;transform:scale(.85) translateY(16px)}
  to{opacity:1;transform:scale(1) translateY(0)}}
/* header */
.mb-head{
  display:flex;align-items:center;justify-content:space-between;
  padding:14px 16px;
  background:linear-gradient(135deg,rgba(0,200,255,.12),rgba(176,108,255,.12));
  border-bottom:1px solid var(--border);flex-shrink:0;
}
.mb-head-left{display:flex;align-items:center;gap:10px}
.mb-av{
  width:36px;height:36px;border-radius:10px;flex-shrink:0;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  display:flex;align-items:center;justify-content:center;
  font-size:18px;box-shadow:0 0 14px rgba(0,200,255,.4);
}
.mb-title{font-size:14px;font-weight:700;color:#fff}
.mb-online{
  font-family:var(--mono);font-size:9px;letter-spacing:1.5px;
  color:var(--green);display:flex;align-items:center;gap:4px;margin-top:1px;
}
.mb-online::before{content:'';width:5px;height:5px;border-radius:50%;
  background:var(--green);box-shadow:0 0 5px var(--green);
  animation:mbPulse 1.5s infinite}
@keyframes mbPulse{0%,100%{opacity:1}50%{opacity:.4}}
.mb-close{
  background:transparent;border:none;color:var(--text3);
  font-size:18px;cursor:pointer;padding:2px 6px;border-radius:6px;
  transition:all .2s;line-height:1;
}
.mb-close:hover{background:rgba(255,59,92,.15);color:var(--red)}
/* messages area */
#mb-messages{
  flex:1;overflow-y:auto;padding:14px 14px 6px;
  display:flex;flex-direction:column;gap:10px;
  min-height:200px;max-height:320px;
  scroll-behavior:smooth;
}
#mb-messages::-webkit-scrollbar{width:3px}
#mb-messages::-webkit-scrollbar-thumb{background:var(--border2);border-radius:2px}
/* quick chips */
.mb-chips{
  display:flex;flex-wrap:wrap;gap:6px;padding:8px 14px;
  border-top:1px solid var(--border);flex-shrink:0;
}
.mb-chip{
  padding:5px 11px;border-radius:14px;border:1px solid var(--border2);
  background:rgba(0,200,255,.04);color:var(--text2);
  font-size:11px;cursor:pointer;font-family:var(--sans);
  transition:all .2s;white-space:nowrap;
}
.mb-chip:hover{border-color:var(--cyan);color:var(--cyan);background:rgba(0,200,255,.08)}
/* input row */
.mb-input-row{
  display:flex;gap:8px;padding:10px 12px 12px;
  border-top:1px solid var(--border);flex-shrink:0;
  align-items:flex-end;
}
#mb-input{
  flex:1;background:rgba(0,200,255,.05);border:1px solid var(--border);
  border-radius:10px;color:var(--text);padding:8px 11px;
  font-size:13px;font-family:var(--sans);outline:none;
  resize:none;max-height:80px;line-height:1.5;
  transition:border .2s;
}
#mb-input:focus{border-color:rgba(0,200,255,.4)}
#mb-input::placeholder{color:var(--text3)}
#mb-send{
  width:34px;height:34px;flex-shrink:0;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  border:none;border-radius:9px;cursor:pointer;
  display:flex;align-items:center;justify-content:center;
  transition:all .2s;
}
#mb-send:hover{opacity:.88;transform:scale(1.06)}
#mb-send:disabled{opacity:.4;cursor:not-allowed;transform:none}
#mb-send svg{width:15px;height:15px;fill:#08111e}
/* message bubbles */
.mb-msg-wrap{display:flex;gap:7px;max-width:95%}
.mb-msg-wrap.user{align-self:flex-end;flex-direction:row-reverse}
.mb-msg-wrap.bot{align-self:flex-start}
.mb-bubble{
  padding:9px 13px;border-radius:13px;font-size:13px;line-height:1.6;
}
.mb-msg-wrap.user .mb-bubble{
  background:linear-gradient(135deg,rgba(0,200,255,.25),rgba(176,108,255,.2));
  border:1px solid rgba(0,200,255,.25);color:var(--text);
  border-bottom-right-radius:3px;
}
.mb-msg-wrap.bot .mb-bubble{
  background:var(--surface2);border:1px solid var(--border);
  color:var(--text);border-bottom-left-radius:3px;
}
.mb-bubble p{margin-bottom:6px}.mb-bubble p:last-child{margin-bottom:0}
.mb-bubble ul{padding-left:14px;margin:4px 0}.mb-bubble li{margin-bottom:3px}
.mb-bubble strong{color:var(--cyan);font-weight:600}
.mb-msg-wrap.user .mb-bubble strong{color:#fff}
/* typing dots */
.mb-typing{display:flex;align-items:center;gap:3px;padding:9px 13px;
  background:var(--surface2);border:1px solid var(--border);
  border-radius:13px;border-bottom-left-radius:3px;width:fit-content}
.mb-dot{width:5px;height:5px;border-radius:50%;background:var(--text3);
  animation:mbDot 1.2s infinite}
.mb-dot:nth-child(2){animation-delay:.2s}
.mb-dot:nth-child(3){animation-delay:.4s}
@keyframes mbDot{0%,60%,100%{transform:translateY(0)}
  30%{transform:translateY(-5px);background:var(--cyan)}}
/* toggle button */
#medbot-toggle{
  width:68px;height:68px;border-radius:50%;border:none;cursor:pointer;
  background:linear-gradient(145deg,#0a2540,#0d2f4a);
  display:flex;align-items:center;justify-content:center;
  box-shadow:0 0 0 2px rgba(0,200,255,.35),
             0 0 0 5px rgba(0,200,255,.1),
             0 8px 28px rgba(0,0,0,.6);
  transition:all .35s cubic-bezier(.34,1.56,.64,1);
  position:relative;overflow:visible;
}
#medbot-toggle:hover{
  transform:scale(1.12) translateY(-3px);
  box-shadow:0 0 0 2px rgba(0,200,255,.6),
             0 0 0 6px rgba(0,200,255,.18),
             0 14px 36px rgba(0,200,255,.35);
}
#medbot-toggle:hover .dr-coat{ filter:brightness(1.15) }
/* ripple ring on hover */
#medbot-toggle::before{
  content:'';position:absolute;inset:-6px;border-radius:50%;
  border:1.5px solid rgba(0,200,255,.4);
  animation:fabRing 2s ease-in-out infinite;
}
#medbot-toggle::after{
  content:'';position:absolute;inset:-12px;border-radius:50%;
  border:1px solid rgba(0,200,255,.15);
  animation:fabRing 2s ease-in-out infinite .6s;
}
@keyframes fabRing{
  0%{transform:scale(.92);opacity:.8}
  60%{transform:scale(1.06);opacity:.4}
  100%{transform:scale(.92);opacity:.8}
}
#medbot-toggle .mt-ping{
  position:absolute;top:2px;right:2px;width:14px;height:14px;
  background:var(--green);border-radius:50%;border:2px solid #08111e;
  animation:pingGrow 1.6s infinite;z-index:2;
}
@keyframes pingGrow{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.35);opacity:.65}}
/* close X state */
#medbot-toggle.is-open{ background:linear-gradient(145deg,#1a0a2e,#240d3a) }
#medbot-toggle.is-open::before{ border-color:rgba(176,108,255,.5) }
#medbot-toggle.is-open::after { border-color:rgba(176,108,255,.2) }
#medbot-toggle.is-open{
  box-shadow:0 0 0 2px rgba(176,108,255,.5),
             0 0 0 6px rgba(176,108,255,.12),
             0 8px 28px rgba(176,108,255,.3);
}
.fab-close-x{
  font-size:22px;font-weight:300;color:#c8a0ff;line-height:1;
  display:none;
}
.fab-doctor{ display:flex;align-items:center;justify-content:center }

/* SCROLL INDICATOR */
.scroll-hint{
  position:absolute;bottom:36px;left:50%;transform:translateX(-50%);
  display:flex;flex-direction:column;align-items:center;gap:6px;
  font-family:var(--mono);font-size:10px;color:var(--text3);letter-spacing:2px;
  animation:fadeSlideUp 1s 0.8s ease both;
}
.scroll-line{width:1px;height:40px;background:linear-gradient(to bottom,var(--cyan),transparent);
  animation:scrollPulse 1.5s ease-in-out infinite}
@keyframes scrollPulse{0%{transform:scaleY(0);transform-origin:top}
  50%{transform:scaleY(1);transform-origin:top}
  100%{transform:scaleY(0);transform-origin:bottom}}

/* ═══════════════════════════════════════
   UPLOAD SECTION
═══════════════════════════════════════ */
#scan-section{
  position:relative;z-index:10;
  padding:80px 40px;max-width:1300px;margin:0 auto;
}
.section-label{
  font-family:var(--mono);font-size:11px;font-weight:500;
  letter-spacing:3px;text-transform:uppercase;
  color:var(--cyan);margin-bottom:10px;
  display:flex;align-items:center;gap:10px;
}
.section-label::after{content:'';flex:1;height:1px;
  background:linear-gradient(to right,var(--border2),transparent)}
.section-title{font-size:clamp(24px,3vw,38px);font-weight:800;color:#fff;
  margin-bottom:48px;letter-spacing:-1px}
.section-title span{
  background:linear-gradient(90deg,var(--cyan),var(--purple));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}

/* SCAN GRID */
.scan-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
@media(max-width:900px){.scan-grid{grid-template-columns:1fr}}

/* PANEL */
.panel{
  background:var(--panel);border:1px solid var(--border);border-radius:20px;
  padding:28px;position:relative;overflow:hidden;
  transition:border-color .3s;
}
.panel:hover{border-color:var(--border2)}
.panel::before{
  content:'';position:absolute;top:0;left:0;right:0;height:1px;
  background:linear-gradient(90deg,transparent,var(--cyan),transparent);
  opacity:0;transition:opacity .3s;
}
.panel:hover::before{opacity:1}
.panel-header{display:flex;align-items:center;justify-content:space-between;
  margin-bottom:20px}
.panel-title{font-family:var(--mono);font-size:11px;font-weight:500;
  letter-spacing:2px;text-transform:uppercase;color:var(--text3)}
.panel-badge{font-family:var(--mono);font-size:9px;font-weight:500;
  letter-spacing:1px;text-transform:uppercase;padding:3px 8px;
  border-radius:6px;border:1px solid}

/* DROP ZONE */
#drop-zone{
  border:2px dashed rgba(0,200,255,0.2);border-radius:14px;
  padding:40px 24px;text-align:center;cursor:pointer;
  transition:all .3s;position:relative;overflow:hidden;
  background:rgba(0,200,255,0.02);
}
#drop-zone::after{
  content:'';position:absolute;inset:-2px;
  border-radius:16px;border:2px solid transparent;
  background:linear-gradient(var(--panel),var(--panel)) padding-box,
             linear-gradient(135deg,var(--cyan),var(--purple)) border-box;
  opacity:0;transition:opacity .3s;pointer-events:none;
}
#drop-zone:hover::after,#drop-zone.dragover::after{opacity:1}
#drop-zone:hover,#drop-zone.dragover{
  background:rgba(0,200,255,0.05);
  border-color:transparent;
}
.dz-icon{
  width:64px;height:64px;margin:0 auto 16px;
  background:linear-gradient(135deg,rgba(0,200,255,0.15),rgba(176,108,255,0.15));
  border:1px solid var(--border2);border-radius:16px;
  display:flex;align-items:center;justify-content:center;
  font-size:28px;transition:transform .3s;
}
#drop-zone:hover .dz-icon{transform:scale(1.05) translateY(-2px)}
.dz-title{font-size:15px;font-weight:700;color:#fff;margin-bottom:6px}
.dz-title span{
  background:linear-gradient(90deg,var(--cyan),var(--purple));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}
.dz-sub{font-family:var(--mono);font-size:11px;color:var(--text3);letter-spacing:1px}
#file-input{display:none}

/* PREVIEW */
#preview-wrap{display:none;position:relative;margin-bottom:16px}
#preview-img{
  width:100%;border-radius:12px;display:block;
  max-height:260px;object-fit:contain;
  background:#000;border:1px solid var(--border);
}
.preview-overlay{
  position:absolute;inset:0;border-radius:12px;
  background:linear-gradient(to top,rgba(8,17,30,0.7) 0%,transparent 40%);
  pointer-events:none;
}
#clear-btn{
  position:absolute;top:10px;right:10px;
  background:rgba(8,17,30,0.8);backdrop-filter:blur(8px);
  border:1px solid var(--border2);color:var(--text2);
  border-radius:8px;width:30px;height:30px;cursor:pointer;
  font-size:13px;display:flex;align-items:center;justify-content:center;
  transition:all .2s;
}
#clear-btn:hover{background:var(--red);border-color:var(--red);color:#fff}

/* PATIENT FORM */
.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:16px 0}
.field{display:flex;flex-direction:column;gap:5px}
.field label{
  font-family:var(--mono);font-size:10px;font-weight:500;
  letter-spacing:1.5px;text-transform:uppercase;color:var(--text3)
}
.field input{
  background:rgba(0,200,255,0.04);
  border:1px solid var(--border);border-radius:10px;
  color:var(--text);padding:9px 13px;font-size:13px;
  font-family:var(--sans);outline:none;transition:all .2s;
}
.field input:focus{border-color:rgba(0,200,255,0.4);
  background:rgba(0,200,255,0.07);box-shadow:0 0 0 3px rgba(0,200,255,0.08)}
.field input::placeholder{color:var(--text3)}

/* BUTTONS */
.btn-analyse{
  width:100%;padding:15px;margin-top:4px;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  border:none;border-radius:12px;color:#08111e;
  font-family:var(--sans);font-size:14px;font-weight:800;
  letter-spacing:0.5px;cursor:pointer;
  display:flex;align-items:center;justify-content:center;gap:9px;
  transition:all .3s;position:relative;overflow:hidden;
}
.btn-analyse::before{
  content:'';position:absolute;inset:0;
  background:linear-gradient(135deg,var(--purple),var(--cyan));
  opacity:0;transition:opacity .3s;
}
.btn-analyse:hover::before{opacity:1}
.btn-analyse:hover{transform:translateY(-2px);
  box-shadow:0 8px 30px rgba(0,200,255,0.4)}
.btn-analyse:disabled{opacity:.4;cursor:not-allowed;transform:none;box-shadow:none}
.btn-analyse span{position:relative;z-index:1}

.btn-row{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}
.btn-sm{
  padding:10px;border-radius:10px;font-family:var(--sans);
  font-size:12px;font-weight:600;cursor:pointer;
  display:flex;align-items:center;justify-content:center;gap:6px;
  transition:all .2s;border:1px solid var(--border);
  background:rgba(255,255,255,0.03);color:var(--text2);
}
.btn-sm:hover{border-color:var(--border2);color:#fff;background:rgba(0,200,255,0.07)}
.btn-sm.green{border-color:rgba(0,255,136,0.3);color:var(--green)}
.btn-sm.green:hover{background:rgba(0,255,136,0.07)}
.btn-sm.amber{border-color:rgba(255,179,0,0.3);color:var(--amber)}
.btn-sm.amber:hover{background:rgba(255,179,0,0.07)}
.btn-sm.cyan{border-color:rgba(0,200,255,0.3);color:var(--cyan)}
.btn-sm.cyan:hover{background:rgba(0,200,255,0.07)}
.btn-sm.purple{border-color:rgba(176,108,255,0.3);color:var(--purple)}
.btn-sm.purple:hover{background:rgba(176,108,255,0.07)}
.btn-sm[style*="display:none"]{display:none!important}

.saved-pill{
  display:none;margin-top:8px;padding:8px 14px;
  background:rgba(0,255,136,0.08);border:1px solid rgba(0,255,136,0.25);
  border-radius:8px;font-family:var(--mono);font-size:11px;
  color:var(--green);text-align:center;letter-spacing:1px;
}

/* ═══════════════════════════════════════
   RESULTS PANEL
═══════════════════════════════════════ */
.diagnosis-card{
  background:rgba(0,200,255,0.04);border:1px solid rgba(0,200,255,0.15);
  border-radius:14px;padding:18px;margin-bottom:18px;
  display:flex;align-items:center;gap:14px;
  position:relative;overflow:hidden;
}
.diagnosis-card::before{
  content:'';position:absolute;top:0;left:0;right:0;height:1px;
  background:linear-gradient(90deg,transparent,var(--cyan),transparent);
}
.diag-icon-wrap{
  width:48px;height:48px;border-radius:12px;flex-shrink:0;
  display:flex;align-items:center;justify-content:center;font-size:24px;
  border:1px solid var(--border2);background:rgba(0,200,255,0.08);
}
.diag-eyebrow{font-family:var(--mono);font-size:9px;letter-spacing:2px;
  text-transform:uppercase;color:var(--text3);margin-bottom:4px}
.diag-name{font-size:18px;font-weight:800;letter-spacing:-0.5px;margin-bottom:3px}
.diag-conf{font-family:var(--mono);font-size:12px;color:var(--text2)}
.conf-accent{font-weight:700;color:var(--cyan)}

/* PROB BARS */
.prob-list{display:flex;flex-direction:column;gap:10px}
.prob-item{display:flex;flex-direction:column;gap:4px}
.prob-meta{display:flex;justify-content:space-between;
  font-size:12px;align-items:center}
.prob-label{color:var(--text);font-weight:500}
.prob-pct{font-family:var(--mono);font-size:11px;color:var(--text3);font-weight:500}
.prob-track{height:4px;background:rgba(255,255,255,0.05);border-radius:2px;overflow:hidden}
.prob-fill{height:100%;border-radius:2px;
  transition:width 1s cubic-bezier(.4,0,.2,1);width:0;position:relative}
.prob-fill::after{
  content:'';position:absolute;right:0;top:0;bottom:0;width:3px;
  background:inherit;filter:brightness(1.5);border-radius:2px;
}
.prob-item.top .prob-label{color:var(--cyan);font-weight:700}
.prob-item.top .prob-pct{color:var(--cyan)}

/* EMPTY STATE */
.empty-state{
  display:flex;flex-direction:column;align-items:center;justify-content:center;
  text-align:center;padding:40px 20px;gap:14px;min-height:260px;
}
.empty-ring{
  width:80px;height:80px;border-radius:50%;
  border:2px dashed rgba(0,200,255,0.15);
  display:flex;align-items:center;justify-content:center;
  font-size:32px;color:var(--text3);
  animation:spinSlow 8s linear infinite;
}
@keyframes spinSlow{to{transform:rotate(360deg)}}
.empty-title{font-size:14px;font-weight:600;color:var(--text2)}
.empty-sub{font-family:var(--mono);font-size:11px;color:var(--text3);
  letter-spacing:1px;max-width:200px;line-height:1.6}

/* ERROR */
#error-msg{
  display:none;background:rgba(255,59,92,0.08);
  border:1px solid rgba(255,59,92,0.3);border-radius:10px;
  padding:10px 14px;font-family:var(--mono);font-size:12px;
  color:var(--red);margin-top:10px;letter-spacing:0.5px;
}

/* GRAD-CAM PANEL */
#gradcam-panel{display:none;animation:fadeIn .4s ease}
@keyframes fadeIn{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.hm-tabs{display:flex;gap:6px;margin-bottom:14px}
.hm-tab{
  padding:5px 13px;border-radius:20px;
  border:1px solid var(--border);background:transparent;
  color:var(--text3);font-family:var(--mono);font-size:11px;
  letter-spacing:1px;cursor:pointer;transition:all .2s;
}
.hm-tab.on{background:var(--amber);color:var(--ink);border-color:var(--amber);font-weight:700}
.hm-tab:hover:not(.on){border-color:rgba(255,179,0,0.4);color:var(--amber)}
.hm-img-wrap{border-radius:12px;overflow:hidden;
  background:#000;margin-bottom:12px;border:1px solid var(--border)}
.hm-img-wrap img{width:100%;display:block}
.colorbar-wrap{display:flex;align-items:center;gap:10px;
  margin-bottom:14px;font-family:var(--mono);font-size:10px;color:var(--text3)}
.colorbar-track{flex:1;height:8px;border-radius:4px;
  background:linear-gradient(to right,#00008b,#0000ff,#00ffff,#00ff00,#ffff00,#ff7f00,#ff0000)}
.xai-info{background:rgba(255,179,0,0.04);border:1px solid rgba(255,179,0,0.15);
  border-radius:12px;padding:14px}
.xai-row{display:flex;align-items:flex-start;gap:10px;margin-bottom:9px}
.xai-row:last-child{margin-bottom:0}
.xai-dot{width:10px;height:10px;border-radius:50%;flex-shrink:0;margin-top:3px}
.xai-label{font-size:12px;font-weight:700;color:var(--text);margin-bottom:2px}
.xai-desc{font-family:var(--mono);font-size:10px;color:var(--text3);
  letter-spacing:0.5px;line-height:1.6}
.gc-loading{display:flex;flex-direction:column;align-items:center;
  justify-content:center;min-height:160px;gap:12px;color:var(--text3)}
.gc-spin{width:36px;height:36px;
  border:2px solid rgba(255,179,0,0.15);border-top-color:var(--amber);
  border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}

/* ═══════════════════════════════════════
   FEATURES SECTION
═══════════════════════════════════════ */
#features{position:relative;z-index:10;padding:80px 40px;max-width:1300px;margin:0 auto}
.feat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.feat-card{
  padding:24px;border:1px solid var(--border);border-radius:18px;
  background:var(--surface);transition:all .3s;position:relative;overflow:hidden;
  cursor:default;
}
.feat-card::before{
  content:'';position:absolute;inset:0;border-radius:18px;
  background:linear-gradient(135deg,rgba(0,200,255,0.04),transparent);
  opacity:0;transition:opacity .3s;
}
.feat-card:hover{border-color:var(--border2);transform:translateY(-3px);
  box-shadow:0 12px 40px rgba(0,200,255,0.08)}
.feat-card:hover::before{opacity:1}
.feat-icon{
  width:44px;height:44px;border-radius:12px;
  display:flex;align-items:center;justify-content:center;
  font-size:20px;margin-bottom:14px;border:1px solid var(--border);
}
.feat-title{font-size:15px;font-weight:700;color:#fff;margin-bottom:8px;letter-spacing:-0.3px}
.feat-desc{font-size:13px;color:var(--text2);line-height:1.6}

/* ═══════════════════════════════════════
   DISEASE STRIP
═══════════════════════════════════════ */
#disease-strip{position:relative;z-index:10;padding:0 40px 80px;max-width:1300px;margin:0 auto}
.disease-grid{display:flex;gap:10px;flex-wrap:wrap}
.disease-chip{
  padding:10px 16px;border-radius:12px;border:1px solid;
  font-size:12px;font-weight:600;cursor:default;transition:all .2s;
}
.disease-chip:hover{transform:translateY(-2px)}

/* FOOTER */
footer{
  position:relative;z-index:10;text-align:center;padding:32px;
  border-top:1px solid var(--border);
  font-family:var(--mono);font-size:11px;color:var(--text3);letter-spacing:1px;
}

/* SPINNER */
.spin-sm{
  width:14px;height:14px;border:2px solid rgba(8,17,30,0.3);
  border-top-color:#08111e;border-radius:50%;animation:spin .7s linear infinite
}
.spin-sm.light{border-color:rgba(0,200,255,0.2);border-top-color:var(--cyan)}
.spin-sm.amber{border-color:rgba(255,179,0,0.2);border-top-color:var(--amber)}

/* RESPONSIVE */
@media(max-width:700px){
  nav{padding:12px 20px}
  .hero{padding:100px 20px 50px}
  #scan-section,#features,#disease-strip{padding-left:20px;padding-right:20px}
  .btn-row{grid-template-columns:1fr}
}
</style>
</head>
<body>

<!-- BACKGROUND CANVAS -->
<canvas id="bg-canvas"></canvas>

<!-- NAV -->
<nav>
  <a href="/" class="nav-logo">
    <div class="nav-logo-icon logo-icon">🫁</div>
    <span>PulmoAI</span>
  </a>
  <div class="nav-links">
    <a href="#scan-section" class="nav-link">Scan</a>
    <a href="/find-doctors" class="nav-link">Doctors</a>
    {% if logged_in %}
    <a href="/dashboard" class="nav-link">Dashboard</a>
    <a href="/logout" class="nav-link">Sign out</a>
    {% else %}
    <a href="/login" class="nav-link">Sign in</a>
    <a href="/register" class="nav-link cta">Get Started</a>
    {% endif %}
  </div>
</nav>

<!-- HERO -->
<section class="hero">
  <div class="hero-eyebrow">
    <div class="pulse"></div>
    AI-Powered · V-Net Architecture · 5-Class Detection
  </div>
  <h1 class="hero-title">
    <span class="line1">Diagnose Lung</span>
    <span class="line2">Disease Instantly</span>
  </h1>
  <p class="hero-sub">
    Upload a chest X-ray and get an AI diagnosis in seconds.
    Powered by <strong>V-Net deep learning</strong> with Grad-CAM explainability,
    PDF reports, and personalized patient dashboards.
  </p>
  <div class="hero-diseases">
    <div class="dis-card" style="border-color:#e74c3c44;background:#e74c3c0a;color:#e74c3c">
      <div class="dc-dot" style="background:#e74c3c;box-shadow:0 0 8px #e74c3c"></div>
      <span class="dc-name">Bacterial Pneumonia</span>
    </div>
    <div class="dis-card" style="border-color:#e67e2244;background:#e67e220a;color:#e67e22">
      <div class="dc-dot" style="background:#e67e22;box-shadow:0 0 8px #e67e22"></div>
      <span class="dc-name">COVID-19</span>
    </div>
    <div class="dis-card" style="border-color:#27ae6044;background:#27ae600a;color:#27ae60">
      <div class="dc-dot" style="background:#27ae60;box-shadow:0 0 8px #27ae60"></div>
      <span class="dc-name">Normal</span>
    </div>
    <div class="dis-card" style="border-color:#8e44ad44;background:#8e44ad0a;color:#8e44ad">
      <div class="dc-dot" style="background:#8e44ad;box-shadow:0 0 8px #8e44ad"></div>
      <span class="dc-name">Tuberculosis</span>
    </div>
    <div class="dis-card" style="border-color:#2980b944;background:#2980b90a;color:#2980b9">
      <div class="dc-dot" style="background:#2980b9;box-shadow:0 0 8px #2980b9"></div>
      <span class="dc-name">Viral Pneumonia</span>
    </div>
  </div>
  <a href="#scan-section" class="btn-analyse" style="width:auto;padding:16px 40px;font-size:15px;text-decoration:none">
    <span>🔬 Start Scanning Now</span>
  </a>
  <div class="scroll-hint">
    <div class="scroll-line"></div>
    SCROLL
  </div>
</section>

<!-- ════════════════════════════
     SCAN SECTION
════════════════════════════ -->
<section id="scan-section">
  <div class="section-label">Diagnostic Interface</div>
  <div class="section-title">Upload Your <span>X-Ray</span></div>

  <div class="scan-grid" id="scan-grid">

    <!-- PANEL 1: Upload -->
    <div class="panel">
      <div class="panel-header">
        <div class="panel-title">Image Input</div>
        <div class="panel-badge" style="border-color:rgba(0,200,255,0.3);color:var(--cyan)">
          JPG · PNG · BMP
        </div>
      </div>

      <div id="drop-zone" onclick="document.getElementById('file-input').click()">
        <div class="dz-icon">🫁</div>
        <div class="dz-title"><span>Click to upload</span> or drag & drop</div>
        <div class="dz-sub" style="margin-top:6px">chest x-ray · any resolution</div>
      </div>
      <input type="file" id="file-input" accept="image/*">

      <div id="preview-wrap">
        <img id="preview-img" src="" alt="Preview">
        <div class="preview-overlay"></div>
        <button id="clear-btn" onclick="clearImage()">✕</button>
      </div>

      <div class="form-grid">
        <div class="field">
          <label>Patient Name</label>
          <input type="text" id="patient-name" placeholder="Optional">
        </div>
        <div class="field">
          <label>Age</label>
          <input type="text" id="patient-age" placeholder="Optional">
        </div>
        <div class="field" style="grid-column:1/-1">
          <label>Patient ID</label>
          <input type="text" id="patient-id" placeholder="Optional">
        </div>
      </div>

      <div id="error-msg"></div>

      <button class="btn-analyse" id="analyse-btn" onclick="analyseImage()" disabled>
        <span id="btn-text">🔬 Analyse X-Ray</span>
      </button>

      <!-- Action buttons (shown after result) -->
      <div class="btn-row" id="action-row" style="display:none">
        <button class="btn-sm amber" id="gradcam-btn" onclick="runGradCAM()">
          <span id="gc-text">🔥 Grad-CAM</span>
        </button>
        <button class="btn-sm green" id="download-btn" onclick="downloadReport()">
          <span id="dl-text">📄 PDF Report</span>
        </button>
        <button class="btn-sm cyan" id="chat-btn" onclick="openChat()">
          🤖 Ask MedBot
        </button>
        <button class="btn-sm purple" id="finddr-btn" onclick="window.open('/find-doctors','_blank')">
          📍 Find Doctors
        </button>
      </div>
      {% if logged_in %}
      <button class="btn-sm" id="dash-btn" style="display:none;width:100%;margin-top:8px"
        onclick="window.location.href='/dashboard'">
        📊 View My Dashboard
      </button>
      <div class="saved-pill" id="saved-badge">✓ SCAN SAVED TO DASHBOARD</div>
      {% endif %}
    </div>

    <!-- PANEL 2: Results -->
    <div class="panel" id="result-panel">
      <div class="panel-header">
        <div class="panel-title">Diagnosis Output</div>
        <div class="panel-badge" id="conf-badge"
          style="border-color:rgba(0,200,255,0.2);color:var(--text3)">
          AWAITING INPUT
        </div>
      </div>

      <div class="empty-state" id="empty-state">
        <div class="empty-ring">🔬</div>
        <div class="empty-title">No scan loaded</div>
        <div class="empty-sub">Upload a chest X-ray to begin analysis</div>
      </div>

      <div id="results-panel" style="display:none">
        <div class="diagnosis-card" id="diag-card">
          <div class="diag-icon-wrap" id="diag-icon">🔬</div>
          <div>
            <div class="diag-eyebrow">Detected Condition</div>
            <div class="diag-name" id="diag-name">—</div>
            <div class="diag-conf">Confidence: <span class="conf-accent" id="diag-conf-val">—</span></div>
          </div>
        </div>
        <div class="prob-list" id="prob-list"></div>
      </div>
    </div>

    <!-- PANEL 3: Grad-CAM (slides in) -->
    <div class="panel" id="gradcam-panel" style="display:none;grid-column:1/-1">
      <div class="panel-header">
        <div class="panel-title">Grad-CAM Explainability</div>
        <div class="panel-badge" style="border-color:rgba(255,179,0,0.3);color:var(--amber)">
          XAI · CLASS ACTIVATION
        </div>
      </div>

      <div class="gc-loading" id="gc-loading">
        <div class="gc-spin"></div>
        <span style="font-family:var(--mono);font-size:11px;letter-spacing:2px">
          COMPUTING GRADIENTS...
        </span>
      </div>

      <div id="gc-content" style="display:none">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">
          <div>
            <div class="hm-tabs">
              <button class="hm-tab on" onclick="showView('overlay',this)">Overlay</button>
              <button class="hm-tab" onclick="showView('heatmap',this)">Heatmap</button>
              <button class="hm-tab" onclick="showView('original',this)">Original</button>
            </div>
            <div class="hm-img-wrap">
              <img id="gc-overlay-img" src="" alt="overlay" style="display:block">
              <img id="gc-heatmap-img" src="" alt="heatmap" style="display:none">
              <img id="gc-original-img" src="" alt="original" style="display:none">
            </div>
            <div class="colorbar-wrap">
              <span>LOW</span>
              <div class="colorbar-track"></div>
              <span>HIGH ATTENTION</span>
            </div>
          </div>
          <div>
            <div class="xai-info">
              <div style="font-family:var(--mono);font-size:10px;letter-spacing:2px;
                color:var(--amber);margin-bottom:14px;text-transform:uppercase">
                How to Read
              </div>
              <div class="xai-row">
                <div class="xai-dot" style="background:#ff2222"></div>
                <div>
                  <div class="xai-label">Red Regions</div>
                  <div class="xai-desc">Highest model attention — primary diagnostic evidence</div>
                </div>
              </div>
              <div class="xai-row">
                <div class="xai-dot" style="background:#ffff00"></div>
                <div>
                  <div class="xai-label">Yellow Regions</div>
                  <div class="xai-desc">Moderate influence — secondary supporting features</div>
                </div>
              </div>
              <div class="xai-row">
                <div class="xai-dot" style="background:#0066ff"></div>
                <div>
                  <div class="xai-label">Blue Regions</div>
                  <div class="xai-desc">Low attention — minimal contribution to diagnosis</div>
                </div>
              </div>
              <div style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border);
                font-family:var(--mono);font-size:10px;color:var(--text3);line-height:1.7;
                letter-spacing:0.5px">
                V-Net focused on <strong style="color:var(--amber)" id="gc-disease-label">
                this region</strong> of the lung to make its prediction.
                Red areas indicate abnormal tissue detected by the AI.
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

  </div>
</section>

<!-- ════════════════════════════
     FEATURES
════════════════════════════ -->
<section id="features">
  <div class="section-label">Capabilities</div>
  <div class="section-title">Everything You <span>Need</span></div>
  <div class="feat-grid">
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(0,200,255,0.1);border-color:rgba(0,200,255,0.2)">🧠</div>
      <div class="feat-title">V-Net Deep Learning</div>
      <div class="feat-desc">5-class chest X-ray classification with 87%+ accuracy using a custom 2D V-Net architecture trained from scratch.</div>
    </div>
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(255,179,0,0.1);border-color:rgba(255,179,0,0.2)">🔥</div>
      <div class="feat-title">Grad-CAM Explainability</div>
      <div class="feat-desc">See exactly which regions of the X-ray influenced the diagnosis. Colour heatmaps overlaid on the scan in real time.</div>
    </div>
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(0,255,136,0.1);border-color:rgba(0,255,136,0.2)">📄</div>
      <div class="feat-title">PDF Clinical Reports</div>
      <div class="feat-desc">Professionally formatted downloadable reports with X-ray image, diagnosis, probability bars, symptoms, and recommendations.</div>
    </div>
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(176,108,255,0.1);border-color:rgba(176,108,255,0.2)">🤖</div>
      <div class="feat-title">MedBot AI Chatbot</div>
      <div class="feat-desc">Ask questions about your diagnosis in plain language. MedBot knows all 5 conditions and answers instantly — no API key needed.</div>
    </div>
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(0,200,255,0.1);border-color:rgba(0,200,255,0.2)">📊</div>
      <div class="feat-title">Personal Dashboard</div>
      <div class="feat-desc">Every scan saved to your account. Track history, view trends, and see disease distribution charts — completely private per user.</div>
    </div>
    <div class="feat-card">
      <div class="feat-icon" style="background:rgba(255,59,92,0.1);border-color:rgba(255,59,92,0.2)">📍</div>
      <div class="feat-title">Doctor Finder</div>
      <div class="feat-desc">GPS-powered nearby hospital and clinic search using OpenStreetMap. One click for directions. Shows distance, phone, and hours.</div>
    </div>
  </div>
</section>

<!-- DISEASE STRIP -->
<section id="disease-strip">
  <div class="section-label">Detectable Conditions</div>
  <div class="section-title" style="margin-bottom:24px">5-Class <span>Detection</span></div>
  <div class="disease-grid" id="disease-grid"></div>
</section>

<footer>
  PULMOAI · V-NET LUNG DISEASE DETECTOR · BUILT WITH PYTORCH + FLASK
  <span style="margin:0 12px;opacity:0.3">|</span>
  FOR RESEARCH AND EDUCATIONAL USE ONLY
</footer>

<script>
/* ═══════════════════════════════
   ANIMATED PARTICLE BACKGROUND
═══════════════════════════════ */
(function(){
  const canvas = document.getElementById('bg-canvas');
  const ctx    = canvas.getContext('2d');
  let W, H, particles = [];

  function resize(){
    W = canvas.width  = window.innerWidth;
    H = canvas.height = window.innerHeight;
  }
  resize();
  window.addEventListener('resize', resize);

  function randBetween(a,b){ return a + Math.random()*(b-a) }

  class Particle{
    constructor(){this.reset()}
    reset(){
      this.x   = randBetween(0, W);
      this.y   = randBetween(0, H);
      this.r   = randBetween(0.5, 2.5);
      this.vx  = randBetween(-0.3, 0.3);
      this.vy  = randBetween(-0.4, -0.1);
      this.a   = randBetween(0.1, 0.5);
      this.col = Math.random() > 0.5 ? '0,200,255' : '176,108,255';
    }
    update(){
      this.x += this.vx; this.y += this.vy;
      if(this.y < -5 || this.x < -5 || this.x > W+5) this.reset();
    }
    draw(){
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.r, 0, Math.PI*2);
      ctx.fillStyle = `rgba(${this.col},${this.a})`;
      ctx.fill();
    }
  }

  for(let i=0; i<120; i++) particles.push(new Particle());

  // Draw faint grid lines
  function drawGrid(){
    ctx.strokeStyle = 'rgba(0,200,255,0.025)';
    ctx.lineWidth   = 0.5;
    const step = 80;
    for(let x=0; x<W; x+=step){
      ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke();
    }
    for(let y=0; y<H; y+=step){
      ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke();
    }
  }

  function loop(){
    ctx.clearRect(0,0,W,H);
    drawGrid();
    particles.forEach(p=>{ p.update(); p.draw(); });
    // Connect nearby particles
    for(let i=0; i<particles.length; i++){
      for(let j=i+1; j<particles.length; j++){
        const dx = particles[i].x - particles[j].x;
        const dy = particles[i].y - particles[j].y;
        const d  = Math.sqrt(dx*dx+dy*dy);
        if(d < 90){
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(particles[j].x, particles[j].y);
          ctx.strokeStyle = `rgba(0,200,255,${0.06*(1-d/90)})`;
          ctx.lineWidth = 0.5;
          ctx.stroke();
        }
      }
    }
    requestAnimationFrame(loop);
  }
  loop();
})();

/* ═══════════════════════════════
   DISEASE CHIPS
═══════════════════════════════ */
const CNAMES  = {{ class_names | tojson }};
const CCOLORS = {{ class_colors | tojson }};
const ICONS   = ['🦠','🦠','✅','🫁','🦠'];
const LOGGED_IN = {{ 'true' if logged_in else 'false' }};

const grid = document.getElementById('disease-grid');
CNAMES.forEach((n,i) => {
  const chip = document.createElement('div');
  chip.className = 'disease-chip';
  chip.textContent = ICONS[i] + ' ' + n;
  chip.style.cssText = `color:${CCOLORS[i]};border-color:${CCOLORS[i]}44;background:${CCOLORS[i]}11`;
  grid.appendChild(chip);
});

/* ═══════════════════════════════
   DRAG & DROP
═══════════════════════════════ */
let selectedFile = null, lastResult = null, originalDataURL = null;
const dz = document.getElementById('drop-zone');

dz.addEventListener('dragover',  e=>{e.preventDefault();dz.classList.add('dragover')});
dz.addEventListener('dragleave', ()=>dz.classList.remove('dragover'));
dz.addEventListener('drop', e=>{
  e.preventDefault(); dz.classList.remove('dragover');
  const f=e.dataTransfer.files[0];
  if(f&&f.type.startsWith('image/')) loadFile(f);
});
document.getElementById('file-input').addEventListener('change', e=>{
  if(e.target.files[0]) loadFile(e.target.files[0]);
});

function loadFile(file){
  selectedFile=file; lastResult=null;
  const r=new FileReader();
  r.onload=e=>{
    originalDataURL=e.target.result;
    document.getElementById('preview-img').src=e.target.result;
    document.getElementById('preview-wrap').style.display='block';
    document.getElementById('drop-zone').style.display='none';
    document.getElementById('analyse-btn').disabled=false;
    document.getElementById('action-row').style.display='none';
    document.getElementById('gradcam-panel').style.display='none';
    document.getElementById('empty-state').style.display='flex';
    document.getElementById('results-panel').style.display='none';
    document.getElementById('error-msg').style.display='none';
    setConfBadge('READY','var(--cyan)','rgba(0,200,255,0.2)');
    if(LOGGED_IN){
      document.getElementById('dash-btn').style.display='none';
      document.getElementById('saved-badge').style.display='none';
    }
  };
  r.readAsDataURL(file);
}

function clearImage(){
  selectedFile=null; lastResult=null; originalDataURL=null;
  document.getElementById('preview-wrap').style.display='none';
  document.getElementById('drop-zone').style.display='block';
  document.getElementById('analyse-btn').disabled=true;
  document.getElementById('file-input').value='';
  document.getElementById('action-row').style.display='none';
  document.getElementById('gradcam-panel').style.display='none';
  document.getElementById('empty-state').style.display='flex';
  document.getElementById('results-panel').style.display='none';
  document.getElementById('error-msg').style.display='none';
  setConfBadge('AWAITING INPUT','var(--text3)','rgba(0,200,255,0.1)');
  if(LOGGED_IN){
    document.getElementById('dash-btn').style.display='none';
    document.getElementById('saved-badge').style.display='none';
  }
}

function setConfBadge(text,color,border){
  const b=document.getElementById('conf-badge');
  b.textContent=text; b.style.color=color; b.style.borderColor=border;
}

/* ═══════════════════════════════
   ANALYSE
═══════════════════════════════ */
async function analyseImage(){
  if(!selectedFile) return;
  const btn=document.getElementById('analyse-btn');
  const txt=document.getElementById('btn-text');
  btn.disabled=true;
  txt.innerHTML='<div class="spin-sm"></div> Analysing...';
  const fd=new FormData();
  fd.append('file', selectedFile);
  fd.append('patient_name', document.getElementById('patient-name').value||'');
  fd.append('patient_age',  document.getElementById('patient-age').value||'');
  fd.append('patient_id',   document.getElementById('patient-id').value||'');
  try{
    const res  = await fetch('/predict',{method:'POST',body:fd});
    const data = await res.json();
    if(data.error) throw new Error(data.error);
    lastResult=data;
    showResults(data);
    document.getElementById('action-row').style.display='grid';
    if(LOGGED_IN){
      document.getElementById('dash-btn').style.display='flex';
      document.getElementById('saved-badge').style.display='block';
    }
    // Notify floating MedBot of the new diagnosis
    mbSetDiagnosis(data.predicted_class, data.confidence);
  } catch(e){
    const el=document.getElementById('error-msg');
    el.textContent='⚠ '+e.message; el.style.display='block';
  } finally{
    btn.disabled=false; txt.innerHTML='🔬 Analyse X-Ray';
  }
}

function showResults(data){
  document.getElementById('empty-state').style.display='none';
  document.getElementById('results-panel').style.display='block';
  const color=CCOLORS[data.pred_idx];
  const isNormal = data.pred_idx===2;

  document.getElementById('diag-icon').textContent = isNormal?'✅':'⚠️';
  document.getElementById('diag-name').textContent = data.display_name;
  document.getElementById('diag-name').style.color = color;
  document.getElementById('diag-conf-val').textContent = data.confidence+'%';
  document.getElementById('diag-conf-val').style.color = color;
  setConfBadge(data.confidence+'% CONF', color, color+'55');

  // Glow the card border with disease color
  document.getElementById('diag-card').style.borderColor = color+'44';
  document.getElementById('diag-card').style.background  = color+'08';

  const list=document.getElementById('prob-list');
  list.innerHTML='';
  [...data.probabilities.map((p,i)=>({p,i}))]
    .sort((a,b)=>b.p-a.p)
    .forEach(({p,i})=>{
      const div=document.createElement('div');
      div.className='prob-item'+(i===data.pred_idx?' top':'');
      div.innerHTML=`
        <div class="prob-meta">
          <span class="prob-label">${data.display_names[i]}</span>
          <span class="prob-pct">${p.toFixed(1)}%</span>
        </div>
        <div class="prob-track">
          <div class="prob-fill" style="background:${CCOLORS[i]}" data-w="${p}"></div>
        </div>`;
      list.appendChild(div);
    });
  requestAnimationFrame(()=>{
    document.querySelectorAll('.prob-fill').forEach(b=>b.style.width=b.dataset.w+'%');
  });
}

/* ═══════════════════════════════
   GRAD-CAM
═══════════════════════════════ */
async function runGradCAM(){
  if(!selectedFile||!lastResult) return;
  const btn=document.getElementById('gradcam-btn');
  const txt=document.getElementById('gc-text');
  btn.disabled=true;
  txt.innerHTML='<div class="spin-sm amber"></div> Computing...';

  document.getElementById('gradcam-panel').style.display='block';
  document.getElementById('gc-loading').style.display='flex';
  document.getElementById('gc-content').style.display='none';
  setTimeout(()=>document.getElementById('gradcam-panel')
    .scrollIntoView({behavior:'smooth',block:'nearest'}),150);

  const fd=new FormData(); fd.append('file', selectedFile);
  try{
    const res  = await fetch('/gradcam',{method:'POST',body:fd});
    const data = await res.json();
    if(data.error) throw new Error(data.error);
    document.getElementById('gc-overlay-img').src='data:image/png;base64,'+data.overlay;
    document.getElementById('gc-heatmap-img').src='data:image/png;base64,'+data.heatmap;
    document.getElementById('gc-original-img').src=originalDataURL;
    document.getElementById('gc-disease-label').textContent=lastResult.display_name;
    document.getElementById('gc-loading').style.display='none';
    document.getElementById('gc-content').style.display='block';
    txt.innerHTML='🔥 Regenerate';
  } catch(e){
    document.getElementById('gc-loading').innerHTML=
      `<div style="color:var(--red);font-family:var(--mono);font-size:11px;
        text-align:center;letter-spacing:1px">
        ⚠ GRAD-CAM ERROR<br>
        <span style="color:var(--text3)">${e.message}</span>
      </div>`;
    txt.innerHTML='🔥 Grad-CAM';
  } finally{ btn.disabled=false; }
}

function showView(view,btn){
  document.querySelectorAll('.hm-tab').forEach(b=>b.classList.remove('on'));
  btn.classList.add('on');
  document.getElementById('gc-overlay-img').style.display=view==='overlay'?'block':'none';
  document.getElementById('gc-heatmap-img').style.display=view==='heatmap'?'block':'none';
  document.getElementById('gc-original-img').style.display=view==='original'?'block':'none';
}

/* ═══════════════════════════════
   PDF + CHAT + DOCTORS
═══════════════════════════════ */
async function downloadReport(){
  if(!selectedFile||!lastResult) return;
  const btn=document.getElementById('download-btn');
  const txt=document.getElementById('dl-text');
  btn.disabled=true;
  txt.innerHTML='<div class="spin-sm light"></div>';
  const fd=new FormData();
  fd.append('file', selectedFile);
  fd.append('patient_name', document.getElementById('patient-name').value||'Anonymous');
  fd.append('patient_age',  document.getElementById('patient-age').value||'—');
  fd.append('patient_id',   document.getElementById('patient-id').value||'—');
  try{
    const res=await fetch('/download_report',{method:'POST',body:fd});
    if(!res.ok) throw new Error('PDF generation failed');
    const blob=await res.blob();
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a');
    a.href=url; a.download=`lung_report_${lastResult.predicted_class}.pdf`;
    document.body.appendChild(a); a.click();
    document.body.removeChild(a); URL.revokeObjectURL(url);
  } catch(e){ alert('PDF error: '+e.message); }
  finally{ btn.disabled=false; txt.innerHTML='📄 PDF Report'; }
}

function openChat(){
  // Open the floating MedBot widget instead of a new tab
  if(!mbOpen) mbToggleFn();
}

/* ═══════════════════════════════
   SMOOTH SCROLL FOR NAV LINKS
═══════════════════════════════ */
document.querySelectorAll('a[href^="#"]').forEach(a=>{
  a.addEventListener('click',e=>{
    const target=document.querySelector(a.getAttribute('href'));
    if(target){e.preventDefault();target.scrollIntoView({behavior:'smooth'})}
  });
});
</script>

<!-- ════════════════════════════════
     FLOATING MEDBOT WIDGET
     (HTML must come BEFORE the JS
      so getElementById works)
════════════════════════════════ -->
<div id="medbot-fab">
  <div id="medbot-window">
    <div class="mb-head">
      <div class="mb-head-left">
        <div class="mb-av">
          <svg width="22" height="22" viewBox="0 0 42 42" fill="none" xmlns="http://www.w3.org/2000/svg">
            <ellipse cx="21" cy="33" rx="12" ry="7" fill="#e8f4ff" opacity=".9"/>
            <path d="M17 26 L21 30 L25 26 L23 22 L19 22 Z" fill="#fff"/>
            <rect x="18" y="22" width="6" height="8" rx="1" fill="#38b2f0"/>
            <path d="M16 26 Q11 28 11 33 Q11 37 15 37 Q17 37 17 35" stroke="#00c8ff" stroke-width="1.8" fill="none" stroke-linecap="round"/>
            <circle cx="17" cy="35.5" r="2.5" fill="#00c8ff" opacity=".9"/>
            <circle cx="17" cy="35.5" r="1.3" fill="#fff"/>
            <rect x="19" y="17" width="4" height="5.5" rx="2" fill="#f4c896"/>
            <ellipse cx="21" cy="13.5" rx="6" ry="6.5" fill="#f4c896"/>
            <ellipse cx="21" cy="8.5" rx="6" ry="3.5" fill="#2d1a6e"/>
            <rect x="15" y="8" width="12" height="4" fill="#2d1a6e"/>
            <ellipse cx="18.8" cy="13" rx="1.1" ry="1.2" fill="#1a0a3e"/>
            <ellipse cx="23.2" cy="13" rx="1.1" ry="1.2" fill="#1a0a3e"/>
            <circle cx="19.2" cy="12.5" r=".4" fill="#fff"/>
            <circle cx="23.6" cy="12.5" r=".4" fill="#fff"/>
            <path d="M18.5 16 Q21 18 23.5 16" stroke="#c0714a" stroke-width="1" fill="none" stroke-linecap="round"/>
          </svg>
        </div>
        <div>
          <div class="mb-title">MedBot</div>
          <div class="mb-online">ONLINE · LUNG SPECIALIST AI</div>
        </div>
      </div>
      <button class="mb-close" onclick="mbToggleFn()">✕</button>
    </div>
    <div id="mb-messages"></div>
    <div class="mb-chips">
      <button class="mb-chip" onclick="mbChip('What does my diagnosis mean?')">My diagnosis?</button>
      <button class="mb-chip" onclick="mbChip('What are the symptoms?')">Symptoms?</button>
      <button class="mb-chip" onclick="mbChip('Is this contagious?')">Contagious?</button>
      <button class="mb-chip" onclick="mbChip('When should I go to hospital?')">Hospital?</button>
      <button class="mb-chip" onclick="mbChip('What treatment is given?')">Treatment?</button>
    </div>
    <div class="mb-input-row">
      <textarea id="mb-input" rows="1" placeholder="Ask about your diagnosis..."></textarea>
      <button id="mb-send" title="Send">
        <svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>
      </button>
    </div>
  </div>
  <button id="medbot-toggle" aria-label="Open MedBot">
    <div class="mt-ping"></div>
    <!-- Doctor SVG illustration -->
    <svg class="fab-doctor" width="42" height="42" viewBox="0 0 42 42" fill="none" xmlns="http://www.w3.org/2000/svg">
      <!-- white coat body -->
      <ellipse cx="21" cy="33" rx="12" ry="7" fill="#e8f4ff" opacity=".95"/>
      <!-- coat lapels / collar -->
      <path d="M17 26 L21 30 L25 26 L23 22 L19 22 Z" fill="#ffffff"/>
      <!-- blue scrubs under coat -->
      <rect x="18" y="22" width="6" height="8" rx="1" fill="#38b2f0"/>
      <!-- stethoscope tube -->
      <path d="M16 26 Q11 28 11 33 Q11 37 15 37 Q17 37 17 35" stroke="#00c8ff" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <!-- stethoscope earpiece left -->
      <circle cx="11" cy="33.5" r="2.2" fill="none" stroke="#00c8ff" stroke-width="1.6"/>
      <!-- stethoscope chest piece glow -->
      <circle cx="17" cy="35.5" r="2.5" fill="#00c8ff" opacity=".9"/>
      <circle cx="17" cy="35.5" r="1.3" fill="#fff"/>
      <!-- neck -->
      <rect x="19" y="17" width="4" height="5.5" rx="2" fill="#f4c896"/>
      <!-- head -->
      <ellipse cx="21" cy="13.5" rx="6" ry="6.5" fill="#f4c896"/>
      <!-- hair -->
      <ellipse cx="21" cy="8.5" rx="6" ry="3.5" fill="#2d1a6e"/>
      <rect x="15" y="8" width="12" height="4" rx="0" fill="#2d1a6e"/>
      <!-- left ear -->
      <ellipse cx="15.2" cy="13.5" rx="1.2" ry="1.6" fill="#f4c896"/>
      <!-- right ear -->
      <ellipse cx="26.8" cy="13.5" rx="1.2" ry="1.6" fill="#f4c896"/>
      <!-- eyes -->
      <ellipse cx="18.8" cy="13" rx="1.1" ry="1.2" fill="#1a0a3e"/>
      <ellipse cx="23.2" cy="13" rx="1.1" ry="1.2" fill="#1a0a3e"/>
      <!-- eye shine -->
      <circle cx="19.2" cy="12.5" r=".4" fill="#fff"/>
      <circle cx="23.6" cy="12.5" r=".4" fill="#fff"/>
      <!-- smile -->
      <path d="M18.5 16 Q21 18 23.5 16" stroke="#c0714a" stroke-width="1" fill="none" stroke-linecap="round"/>
      <!-- coat pocket cross (medical) -->
      <rect x="23.5" y="24.5" width="2.5" height=".9" rx=".4" fill="#38b2f0"/>
      <rect x="24.5" y="23.5" width=".9" height="2.5" rx=".4" fill="#38b2f0"/>
      <!-- coat glow edge -->
      <ellipse cx="21" cy="33" rx="12" ry="7" fill="none" stroke="rgba(0,200,255,0.2)" stroke-width=".8"/>
    </svg>
    <!-- close X (shown when open) -->
    <span class="fab-close-x">✕</span>
  </button>
</div>

<!-- MedBot JS — placed AFTER the HTML elements it references -->
<script>
(function(){
  const mbWindow = document.getElementById('medbot-window');
  const mbToggle = document.getElementById('medbot-toggle');
  const mbSend   = document.getElementById('mb-send');
  const mbInput  = document.getElementById('mb-input');
  const mbMsgs   = document.getElementById('mb-messages');
  let mbOpen     = false;
  let mbHistory  = [];
  let mbDiagCtx  = null;
  let mbGreeted  = false;

  /* open / close */
  window.mbToggleFn = function(){
    mbOpen = !mbOpen;
    mbWindow.style.display = mbOpen ? 'flex' : 'none';
    const drIcon  = mbToggle.querySelector('.fab-doctor');
    const closeX  = mbToggle.querySelector('.fab-close-x');
    const ping    = mbToggle.querySelector('.mt-ping');
    if(mbOpen){
      mbToggle.classList.add('is-open');
      if(drIcon)  drIcon.style.display  = 'none';
      if(closeX)  closeX.style.display  = 'block';
      if(ping)    ping.style.display    = 'none';
    } else {
      mbToggle.classList.remove('is-open');
      if(drIcon)  drIcon.style.display  = 'flex';
      if(closeX)  closeX.style.display  = 'none';
      if(ping)    ping.style.display    = 'block';
    }
    if(mbOpen && !mbGreeted){
      mbGreeted = true;
      mbAddBot('Hi! I\'m MedBot 👋 Ask me anything about lung diseases, your diagnosis, symptoms, treatment, or when to see a doctor.');
    }
    if(mbOpen) setTimeout(()=>mbInput.focus(), 100);
  };

  mbToggle.addEventListener('click', window.mbToggleFn);

  /* auto-open after 4s */
  setTimeout(()=>{ if(!mbOpen) window.mbToggleFn(); }, 4000);

  /* add message bubble */
  function mbAddMsg(role, text){
    const wrap = document.createElement('div');
    wrap.className = 'mb-msg-wrap ' + role;
    const bub = document.createElement('div');
    bub.className = 'mb-bubble';
    let html = '', inList = false;
    text.split('\n').filter(l=>l.trim()).forEach(line=>{
      const t = line.trim();
      if(t.startsWith('- ') || t.startsWith('• ')){
        if(!inList){ html += '<ul>'; inList = true; }
        html += '<li>' + t.replace(/^[-•]\s*/,'').replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>') + '</li>';
      } else {
        if(inList){ html += '</ul>'; inList = false; }
        html += '<p>' + t.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>') + '</p>';
      }
    });
    if(inList) html += '</ul>';
    bub.innerHTML = html;
    wrap.appendChild(bub);
    mbMsgs.appendChild(wrap);
    mbMsgs.scrollTop = mbMsgs.scrollHeight;
  }
  function mbAddBot(t){ mbAddMsg('bot', t); }

  /* typing indicator */
  function mbShowTyping(){
    const w = document.createElement('div');
    w.className = 'mb-msg-wrap bot'; w.id = 'mb-typing';
    w.innerHTML = '<div class="mb-typing"><div class="mb-dot"></div><div class="mb-dot"></div><div class="mb-dot"></div></div>';
    mbMsgs.appendChild(w);
    mbMsgs.scrollTop = mbMsgs.scrollHeight;
  }
  function mbHideTyping(){ const e=document.getElementById('mb-typing'); if(e) e.remove(); }

  /* send message */
  async function mbSendMessage(){
    const text = mbInput.value.trim();
    if(!text) return;
    mbInput.value = ''; mbInput.style.height = 'auto';
    mbAddMsg('user', text);
    mbSend.disabled = true;
    mbShowTyping();

    let content = text;
    if(mbHistory.length === 0 && mbDiagCtx){
      content = '[Patient X-ray diagnosis: ' + mbDiagCtx.disease.replace(/_/g,' ') +
        ' with ' + parseFloat(mbDiagCtx.confidence).toFixed(1) + '% confidence]\n\nPatient question: ' + text;
    }
    mbHistory.push({role:'user', content});

    try{
      const res  = await fetch('/chatbot/ask',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({message: content, diagnosis: mbDiagCtx ? mbDiagCtx.disease : null})
      });
      const data = await res.json();
      mbHideTyping();
      const reply = data.reply || 'Sorry, I could not process that. Please try again.';
      mbHistory.push({role:'assistant', content: reply});
      mbAddBot(reply);
    } catch(e){
      mbHideTyping();
      mbAddBot('Sorry, there was a connection error. Please try again.');
    } finally{
      mbSend.disabled = false;
      mbInput.focus();
    }
  }

  /* quick chips */
  window.mbChip = function(question){
    if(!mbOpen) window.mbToggleFn();
    mbInput.value = question;
    mbSendMessage();
  };

  /* expose so analyseImage() can call it */
  window.mbSetDiagnosis = function(disease, confidence){
    mbDiagCtx = {disease, confidence};
    if(mbOpen && mbGreeted){
      mbAddBot('I can see your X-ray was diagnosed as **' + disease.replace(/_/g,' ') +
        '** with **' + parseFloat(confidence).toFixed(1) + '%** confidence. Ask me anything about this result!');
    }
  };

  mbInput.addEventListener('keydown', e=>{
    if(e.key==='Enter' && !e.shiftKey){ e.preventDefault(); mbSendMessage(); }
  });
  mbInput.addEventListener('input', ()=>{
    mbInput.style.height='auto';
    mbInput.style.height=Math.min(mbInput.scrollHeight,80)+'px';
  });
  mbSend.addEventListener('click', mbSendMessage);
})();
</script>

</body>
</html>"""

# =============================================================================
# ROUTES
# =============================================================================

@app.route('/')
def index():
    return render_template_string(
        HOME_HTML,
        class_names  = DISPLAY_NAMES,
        class_colors = CLASS_COLORS,
        logged_in    = current_user.is_authenticated,
    )


@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    try:
        pil_image = Image.open(io.BytesIO(request.files['file'].read()))
        result    = predict_image(pil_image)
        if current_user.is_authenticated:
            scan = Diagnosis(
                user_id      = current_user.id,
                disease      = result['predicted_class'],
                display_name = result['display_name'],
                confidence   = result['confidence'],
                probabilities= ','.join(str(p) for p in result['probabilities']),
                patient_name = request.form.get('patient_name','').strip() or None,
                patient_age  = request.form.get('patient_age','').strip()  or None,
                patient_id   = request.form.get('patient_id','').strip()   or None,
            )
            db.session.add(scan)
            db.session.commit()
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/gradcam', methods=['POST'])
def gradcam():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    try:
        pil_image = Image.open(io.BytesIO(request.files['file'].read()))
        result    = predict_image(pil_image)
        overlay_b64, cam_b64, error = generate_gradcam_safe(
            model, pil_image, result['pred_idx'], IMAGE_SIZE, DEVICE, transform)
        if error:
            return jsonify({'error': error}), 500
        return jsonify({
            'overlay'     : overlay_b64,
            'heatmap'     : cam_b64,
            'disease'     : result['predicted_class'],
            'display_name': result['display_name'],
            'confidence'  : result['confidence'],
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/download_report', methods=['POST'])
def download_report():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    try:
        pil_image = Image.open(io.BytesIO(request.files['file'].read()))
        result    = predict_image(pil_image)
        pdf_bytes = generate_pdf_report(
            prediction_result = result,
            pil_image         = pil_image,
            patient_name      = request.form.get('patient_name','Anonymous'),
            patient_age       = request.form.get('patient_age','—'),
            patient_id        = request.form.get('patient_id','—'),
        )
        return send_file(io.BytesIO(pdf_bytes), mimetype='application/pdf',
            as_attachment=True,
            download_name=f"lung_report_{result['predicted_class']}.pdf")
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("\n" + "="*60)
    print("  PulmoAI — Lung Disease Detector")
    print("="*60)
    print(f"  Device    : {DEVICE}")
    print(f"  Open      : http://localhost:5000\n")
    app.run(host='0.0.0.0', port=5000, debug=False)