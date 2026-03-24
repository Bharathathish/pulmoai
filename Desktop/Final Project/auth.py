# =============================================================================
# FILE: auth.py
# PURPOSE: Eye-catching clinical-futuristic login & register pages
#          Matches the PulmoAI home page aesthetic
# =============================================================================

from flask import Blueprint, request, jsonify, redirect, url_for, render_template_string
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, User

auth_bp = Blueprint('auth', __name__)

# =============================================================================
# SHARED BASE — particle bg + fonts + tokens (same as home page)
# =============================================================================

BASE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ page_title }} — PulmoAI</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=JetBrains+Mono:wght@300;400;500&display=swap" rel="stylesheet">
<style>
:root{
  --ink:#08111e;--ink2:#0d1a2b;--surface:#0f1f30;--surface2:#142333;
  --panel:#162840;--border:rgba(0,200,255,0.1);--border2:rgba(0,200,255,0.22);
  --cyan:#00c8ff;--cyan2:#00e5ff;--green:#00ff88;--amber:#ffb300;
  --red:#ff3b5c;--purple:#b06cff;
  --text:#c8e6f5;--text2:#7aafc8;--text3:#3d6880;
  --mono:'JetBrains Mono',monospace;--sans:'Syne',sans-serif;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;overflow:hidden}
body{
  background:var(--ink);color:var(--text);
  font-family:var(--sans);font-size:15px;
  display:flex;align-items:center;justify-content:center;
  min-height:100vh;position:relative;
}

/* scanlines */
body::after{content:'';position:fixed;inset:0;z-index:0;pointer-events:none;
  background:repeating-linear-gradient(0deg,transparent,transparent 2px,
    rgba(0,0,0,0.03) 2px,rgba(0,0,0,0.03) 4px)}

/* canvas bg */
#bg{position:fixed;inset:0;z-index:0;pointer-events:none;opacity:0.55}

/* ── SPLIT LAYOUT ── */
.split{
  position:relative;z-index:10;display:flex;
  width:100%;max-width:980px;height:100vh;
  align-items:stretch;
}

/* LEFT — branding panel */
.split-left{
  flex:1;display:flex;flex-direction:column;
  justify-content:center;padding:60px 52px;
  border-right:1px solid var(--border);
  position:relative;overflow:hidden;
}
.split-left::before{
  content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse 80% 60% at 30% 50%,
    rgba(0,200,255,0.07) 0%,transparent 70%);
  pointer-events:none;
}
.brand-logo{
  display:flex;align-items:center;gap:12px;margin-bottom:48px;
}
.brand-icon{
  width:44px;height:44px;border-radius:12px;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  display:flex;align-items:center;justify-content:center;
  font-size:22px;box-shadow:0 0 24px rgba(0,200,255,0.4);
}
.brand-name{
  font-size:22px;font-weight:800;letter-spacing:-0.5px;
  background:linear-gradient(90deg,var(--cyan),var(--purple));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
}
.left-title{
  font-size:clamp(28px,3.5vw,44px);font-weight:800;
  line-height:1.1;letter-spacing:-2px;color:#fff;margin-bottom:18px;
}
.left-title span{
  display:block;
  background:linear-gradient(90deg,var(--cyan) 0%,var(--purple) 60%,var(--green) 100%);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
  background-size:200% auto;animation:gs 5s linear infinite;
}
@keyframes gs{to{background-position:200% center}}
.left-sub{
  font-size:14px;color:var(--text2);line-height:1.7;
  margin-bottom:44px;max-width:340px;
}
.left-features{display:flex;flex-direction:column;gap:14px}
.lf-item{display:flex;align-items:center;gap:12px;font-size:13px;color:var(--text2)}
.lf-icon{
  width:36px;height:36px;border-radius:10px;flex-shrink:0;
  display:flex;align-items:center;justify-content:center;
  font-size:16px;border:1px solid var(--border);
  background:rgba(0,200,255,0.05);
}
.lf-text{font-family:var(--mono);font-size:11px;letter-spacing:0.5px;color:var(--text2)}

/* RIGHT — form panel */
.split-right{
  width:420px;flex-shrink:0;display:flex;flex-direction:column;
  justify-content:center;padding:52px 48px;
  background:rgba(15,31,48,0.6);backdrop-filter:blur(20px);
}
.form-eyebrow{
  font-family:var(--mono);font-size:10px;font-weight:500;
  letter-spacing:3px;text-transform:uppercase;color:var(--cyan);
  margin-bottom:10px;display:flex;align-items:center;gap:8px;
}
.form-eyebrow::before{content:'';width:20px;height:1px;background:var(--cyan)}
.form-title{
  font-size:28px;font-weight:800;color:#fff;
  letter-spacing:-1px;margin-bottom:6px;
}
.form-sub{font-size:13px;color:var(--text3);margin-bottom:32px}

/* FIELDS */
.field{display:flex;flex-direction:column;gap:6px;margin-bottom:16px}
.field label{
  font-family:var(--mono);font-size:10px;font-weight:500;
  letter-spacing:2px;text-transform:uppercase;color:var(--text3);
}
.field-wrap{position:relative}
.field-icon{
  position:absolute;left:13px;top:50%;transform:translateY(-50%);
  font-size:15px;pointer-events:none;opacity:0.5;
}
.field input{
  width:100%;background:rgba(0,200,255,0.04);
  border:1px solid var(--border);border-radius:11px;
  color:var(--text);padding:11px 13px 11px 40px;
  font-size:14px;font-family:var(--sans);outline:none;
  transition:all .25s;
}
.field input:focus{
  border-color:rgba(0,200,255,0.45);
  background:rgba(0,200,255,0.07);
  box-shadow:0 0 0 3px rgba(0,200,255,0.1);
}
.field input::placeholder{color:var(--text3)}

/* password strength */
.pw-strength{height:3px;border-radius:2px;margin-top:5px;
  background:var(--border);overflow:hidden}
.pw-bar{height:100%;border-radius:2px;width:0;transition:all .3s}

/* SUBMIT BUTTON */
.submit-btn{
  width:100%;padding:14px;margin-top:8px;
  background:linear-gradient(135deg,var(--cyan),var(--purple));
  border:none;border-radius:12px;color:#08111e;
  font-family:var(--sans);font-size:15px;font-weight:800;
  letter-spacing:0.3px;cursor:pointer;
  display:flex;align-items:center;justify-content:center;gap:9px;
  transition:all .3s;position:relative;overflow:hidden;
}
.submit-btn::before{
  content:'';position:absolute;inset:0;
  background:linear-gradient(135deg,var(--purple),var(--cyan));
  opacity:0;transition:opacity .3s;
}
.submit-btn:hover::before{opacity:1}
.submit-btn:hover{transform:translateY(-2px);
  box-shadow:0 8px 28px rgba(0,200,255,0.4)}
.submit-btn span{position:relative;z-index:1}
.submit-btn .spin{
  width:16px;height:16px;border:2px solid rgba(8,17,30,.3);
  border-top-color:#08111e;border-radius:50%;
  animation:spin .7s linear infinite;display:none;
}
@keyframes spin{to{transform:rotate(360deg)}}

/* DIVIDER */
.divider{display:flex;align-items:center;gap:12px;
  margin:20px 0;color:var(--text3);font-family:var(--mono);font-size:11px}
.divider::before,.divider::after{
  content:'';flex:1;height:1px;
  background:linear-gradient(to right,transparent,var(--border),transparent)
}

/* ALT LINK */
.alt-link{text-align:center;font-size:13px;color:var(--text3)}
.alt-link a{
  color:var(--cyan);text-decoration:none;font-weight:600;
  transition:color .2s;
}
.alt-link a:hover{color:var(--cyan2);text-decoration:underline}

/* ALERTS */
.alert{
  padding:10px 14px;border-radius:10px;
  font-family:var(--mono);font-size:11px;letter-spacing:0.5px;
  margin-bottom:16px;border:1px solid;line-height:1.5;
  display:flex;align-items:flex-start;gap:7px;
}
.alert-err{background:rgba(255,59,92,0.08);border-color:rgba(255,59,92,0.3);color:#ff6b85}
.alert-ok{background:rgba(0,255,136,0.07);border-color:rgba(0,255,136,0.25);color:var(--green)}

/* BACK LINK */
.back-link{
  display:inline-flex;align-items:center;gap:6px;
  font-family:var(--mono);font-size:10px;letter-spacing:2px;
  text-transform:uppercase;color:var(--text3);text-decoration:none;
  margin-bottom:36px;transition:color .2s;
}
.back-link:hover{color:var(--cyan)}
.back-link::before{content:'←';font-size:12px}

/* TERMS */
.terms{font-family:var(--mono);font-size:10px;color:var(--text3);
  text-align:center;margin-top:18px;line-height:1.6;letter-spacing:0.5px}
.terms a{color:var(--text2);text-decoration:none}

@media(max-width:740px){
  .split-left{display:none}
  .split-right{width:100%;padding:40px 28px}
  .split{height:auto;min-height:100vh}
  html,body{overflow:auto}
}
</style>
</head>
<body>
<canvas id="bg"></canvas>

<div class="split">
  <!-- LEFT BRANDING -->
  <div class="split-left">
    <div class="brand-logo">
      <div class="brand-icon">🫁</div>
      <div class="brand-name">PulmoAI</div>
    </div>
    <h2 class="left-title">
      AI-Powered<br>
      <span>Lung Diagnosis</span>
    </h2>
    <p class="left-sub">
      Upload a chest X-ray and get instant analysis with Grad-CAM explainability,
      PDF reports, and your personalized health dashboard.
    </p>
    <div class="left-features">
      <div class="lf-item">
        <div class="lf-icon">🧠</div>
        <span class="lf-text">V-NET deep learning · 5-class detection</span>
      </div>
      <div class="lf-item">
        <div class="lf-icon">🔥</div>
        <span class="lf-text">GRAD-CAM heatmaps · explainable AI</span>
      </div>
      <div class="lf-item">
        <div class="lf-icon">📊</div>
        <span class="lf-text">Personal dashboard · scan history</span>
      </div>
      <div class="lf-item">
        <div class="lf-icon">🤖</div>
        <span class="lf-text">MEDBOT chatbot · 24/7 Q&A</span>
      </div>
      <div class="lf-item">
        <div class="lf-icon">📄</div>
        <span class="lf-text">PDF clinical reports · download anytime</span>
      </div>
    </div>
  </div>

  <!-- RIGHT FORM (injected per page) -->
  {{ form_content }}
</div>

<!-- PARTICLE BACKGROUND (same as home) -->
<script>
(function(){
  const c=document.getElementById('bg'),ctx=c.getContext('2d');
  let W,H,pts=[];
  function resize(){W=c.width=window.innerWidth;H=c.height=window.innerHeight}
  resize(); window.addEventListener('resize',resize);
  function rand(a,b){return a+Math.random()*(b-a)}
  class P{
    constructor(){this.reset()}
    reset(){this.x=rand(0,W);this.y=rand(0,H);this.r=rand(.5,2);
      this.vx=rand(-.2,.2);this.vy=rand(-.35,-.05);this.a=rand(.1,.45);
      this.col=Math.random()>.5?'0,200,255':'176,108,255'}
    update(){this.x+=this.vx;this.y+=this.vy;if(this.y<-5||this.x<-5||this.x>W+5)this.reset()}
    draw(){ctx.beginPath();ctx.arc(this.x,this.y,this.r,0,Math.PI*2);
      ctx.fillStyle=`rgba(${this.col},${this.a})`;ctx.fill()}
  }
  for(let i=0;i<80;i++)pts.push(new P());
  function drawGrid(){
    ctx.strokeStyle='rgba(0,200,255,0.025)';ctx.lineWidth=.5;
    for(let x=0;x<W;x+=100){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke()}
    for(let y=0;y<H;y+=100){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke()}
  }
  function loop(){
    ctx.clearRect(0,0,W,H);drawGrid();
    pts.forEach(p=>{p.update();p.draw()});
    for(let i=0;i<pts.length;i++)for(let j=i+1;j<pts.length;j++){
      const dx=pts[i].x-pts[j].x,dy=pts[i].y-pts[j].y,d=Math.sqrt(dx*dx+dy*dy);
      if(d<100){ctx.beginPath();ctx.moveTo(pts[i].x,pts[i].y);
        ctx.lineTo(pts[j].x,pts[j].y);
        ctx.strokeStyle=`rgba(0,200,255,${.05*(1-d/100)})`;
        ctx.lineWidth=.5;ctx.stroke()}
    }
    requestAnimationFrame(loop);
  }
  loop();
})();
</script>
{{ extra_script }}
</body>
</html>"""


# =============================================================================
# REGISTER FORM CONTENT
# =============================================================================

REGISTER_FORM = """
<div class="split-right">
  <a href="/" class="back-link">Back to home</a>
  <div class="form-eyebrow">New Account</div>
  <h1 class="form-title">Create Account</h1>
  <p class="form-sub">Join PulmoAI to save your scan history and access your personal dashboard.</p>

  <div id="alert-box" style="display:none"></div>

  <div class="field">
    <label>Full Name</label>
    <div class="field-wrap">
      <span class="field-icon">👤</span>
      <input type="text" id="name" placeholder="Your full name" autocomplete="name">
    </div>
  </div>
  <div class="field">
    <label>Email Address</label>
    <div class="field-wrap">
      <span class="field-icon">✉</span>
      <input type="email" id="email" placeholder="you@example.com" autocomplete="email">
    </div>
  </div>
  <div class="field">
    <label>Password</label>
    <div class="field-wrap">
      <span class="field-icon">🔒</span>
      <input type="password" id="password" placeholder="Minimum 6 characters"
        oninput="checkStrength(this.value)" autocomplete="new-password">
    </div>
    <div class="pw-strength"><div class="pw-bar" id="pw-bar"></div></div>
  </div>
  <div class="field">
    <label>Confirm Password</label>
    <div class="field-wrap">
      <span class="field-icon">🔑</span>
      <input type="password" id="confirm" placeholder="Repeat password" autocomplete="new-password">
    </div>
  </div>

  <button class="submit-btn" id="submit-btn" onclick="doRegister()">
    <span>Create Account</span>
    <div class="spin" id="spin"></div>
  </button>

  <div class="divider">or</div>
  <div class="alt-link">Already have an account? <a href="/login">Sign in →</a></div>
  <div class="terms">By creating an account you agree to use this for research purposes only.</div>
</div>"""

REGISTER_SCRIPT = """<script>
function checkStrength(pw){
  const bar=document.getElementById('pw-bar');
  const score = (pw.length>=6?1:0)+(pw.length>=10?1:0)+(/[A-Z]/.test(pw)?1:0)+(/[0-9]/.test(pw)?1:0);
  const colors=['#ff3b5c','#ff7b1a','#ffb300','#00ff88'];
  const widths=['25%','50%','75%','100%'];
  bar.style.width  = score>0 ? widths[score-1] : '0';
  bar.style.background = score>0 ? colors[score-1] : 'transparent';
}
function showAlert(msg,ok){
  const b=document.getElementById('alert-box');
  b.style.display='flex';
  b.className='alert '+(ok?'alert-ok':'alert-err');
  b.innerHTML=(ok?'✓ ':'⚠ ')+msg;
}
async function doRegister(){
  const name=document.getElementById('name').value.trim();
  const email=document.getElementById('email').value.trim();
  const password=document.getElementById('password').value;
  const confirm=document.getElementById('confirm').value;
  if(!name||!email||!password){showAlert('Please fill all fields.');return}
  if(password!==confirm){showAlert('Passwords do not match.');return}
  if(password.length<6){showAlert('Password must be at least 6 characters.');return}
  document.getElementById('spin').style.display='block';
  document.getElementById('submit-btn').disabled=true;
  try{
    const res=await fetch('/register',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name,email,password})});
    const data=await res.json();
    if(data.success){
      showAlert('Account created! Redirecting...',true);
      setTimeout(()=>window.location.href='/login?registered=1',1000);
    } else { showAlert(data.error||'Registration failed.'); }
  } catch(e){ showAlert('Network error. Please try again.'); }
  finally{
    document.getElementById('spin').style.display='none';
    document.getElementById('submit-btn').disabled=false;
  }
}
document.addEventListener('keydown',e=>{if(e.key==='Enter')doRegister()});
</script>"""


# =============================================================================
# LOGIN FORM CONTENT
# =============================================================================

LOGIN_FORM = """
<div class="split-right">
  <a href="/" class="back-link">Back to home</a>
  <div class="form-eyebrow">Welcome back</div>
  <h1 class="form-title">Sign In</h1>
  <p class="form-sub">Access your scan history, dashboards, and reports.</p>

  <div id="alert-box" style="display:none"></div>
  {% if registered %}
  <div class="alert alert-ok">✓ Account created! Please sign in.</div>
  {% endif %}

  <div class="field">
    <label>Email Address</label>
    <div class="field-wrap">
      <span class="field-icon">✉</span>
      <input type="email" id="email" placeholder="you@example.com" autocomplete="email">
    </div>
  </div>
  <div class="field">
    <label>Password</label>
    <div class="field-wrap">
      <span class="field-icon">🔒</span>
      <input type="password" id="password" placeholder="Your password" autocomplete="current-password">
    </div>
  </div>

  <button class="submit-btn" id="submit-btn" onclick="doLogin()">
    <span>Sign In to PulmoAI</span>
    <div class="spin" id="spin"></div>
  </button>

  <div class="divider">or</div>
  <div class="alt-link">No account yet? <a href="/register">Create one free →</a></div>
  <div class="alt-link" style="margin-top:10px">
    <a href="/" style="color:var(--text3);font-size:12px">Continue without account →</a>
  </div>
</div>"""

LOGIN_SCRIPT = """<script>
function showAlert(msg,ok){
  const b=document.getElementById('alert-box');
  b.style.display='flex';
  b.className='alert '+(ok?'alert-ok':'alert-err');
  b.innerHTML=(ok?'✓ ':'⚠ ')+msg;
}
async function doLogin(){
  const email=document.getElementById('email').value.trim();
  const password=document.getElementById('password').value;
  if(!email||!password){showAlert('Please enter email and password.');return}
  document.getElementById('spin').style.display='block';
  document.getElementById('submit-btn').disabled=true;
  try{
    const res=await fetch('/login',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({email,password})});
    const data=await res.json();
    if(data.success){
      showAlert('Signed in! Redirecting...',true);
      setTimeout(()=>window.location.href=data.redirect||'/',900);
    } else { showAlert(data.error||'Invalid credentials.'); }
  } catch(e){ showAlert('Network error. Please try again.'); }
  finally{
    document.getElementById('spin').style.display='none';
    document.getElementById('submit-btn').disabled=false;
  }
}
document.addEventListener('keydown',e=>{if(e.key==='Enter')doLogin()});
</script>"""


# =============================================================================
# ROUTES
# =============================================================================

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.dashboard_page'))

    if request.method == 'GET':
        html = BASE.replace('{{ page_title }}', 'Register')\
                   .replace('{{ form_content }}', REGISTER_FORM)\
                   .replace('{{ extra_script }}', REGISTER_SCRIPT)\
                   .replace('{% if registered %}', '')\
                   .replace('{% endif %}', '')
        return html

    data     = request.get_json()
    name     = data.get('name', '').strip()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not name or not email or not password:
        return jsonify({'error': 'All fields are required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered. Please sign in.'}), 400

    hashed = generate_password_hash(password)
    user   = User(name=name, email=email, password=hashed)
    db.session.add(user)
    db.session.commit()
    return jsonify({'success': True})


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.dashboard_page'))

    if request.method == 'GET':
        registered = request.args.get('registered', '')
        form = LOGIN_FORM
        if registered:
            form = form.replace('{% if registered %}', '')\
                       .replace('{% endif %}', '')
        else:
            # Strip the registered block
            import re
            form = re.sub(r'\{%\s*if registered\s*%\}.*?\{%\s*endif\s*%\}',
                          '', form, flags=re.DOTALL)
        html = BASE.replace('{{ page_title }}', 'Sign In')\
                   .replace('{{ form_content }}', form)\
                   .replace('{{ extra_script }}', LOGIN_SCRIPT)
        return html

    data     = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid email or password. Please try again.'}), 401

    login_user(user, remember=True)
    return jsonify({'success': True, 'redirect': '/dashboard'})


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))