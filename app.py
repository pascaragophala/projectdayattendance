
from flask import Flask, request, redirect, url_for, send_file, render_template_string, flash, get_flashed_messages
import csv, os, threading, datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'stadio-soit-secret')

DATA_FILE = os.environ.get('ATTENDANCE_FILE', 'attendance.csv')
lock = threading.Lock()

# STADIO brand colors (rainbow bar palette)
STADIO_COLORS = ['#58c5f2', '#8f6cb3', '#f08a2b', '#8cc34b', '#f6d41b', '#4cc5b2', '#ec7bb1', '#ce4853']

LOGO_URL = os.environ.get('STADIO_LOGO_URL', 'https://stadio.co.za/wp-content/uploads/2023/02/stadiohigheredulogo-1.png')
SHOW_LOGO = os.environ.get('STADIO_SHOW_LOGO', 'true').lower() != 'false'

BASE_HTML = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>SOIT Project Day Attendance</title>
  <style>
    :root{
      --bg:#0b0f1a;
      --panel:#0f1524;
      --ink:#eef2fb;
      --muted:#b6c2dc;
      --border:#1a2133;
      --focus:#2b6ff7;
      --accent:#c9a227;
    }
    *{box-sizing:border-box}
    body{
      margin:0;
      font-family:system-ui,-apple-system,Segoe UI,Roboto,Ubuntu,Helvetica,Arial;
      color:var(--ink);
      background:
        radial-gradient(1200px 600px at 80% -20%, rgba(30,79,163,.30), transparent 60%),
        radial-gradient(1000px 520px at -10% 120%, rgba(201,162,39,.18), transparent 60%),
        linear-gradient(180deg,#0b0f1a,#0e1423 45%,#0b0f1a 100%);
      min-height:100dvh;
    }
    header{max-width:980px;margin:0 auto;padding:22px 16px 8px}
    .header-row{
      display:flex;align-items:center;gap:16px;justify-content:center;flex-wrap:wrap;text-align:center;
    }
    .logo{height:44px;object-fit:contain;filter:drop-shadow(0 4px 12px rgba(0,0,0,.25))}
    .title-wrap{display:flex;flex-direction:column;align-items:center;gap:4px}
    .title{font-size:26px;margin:0;letter-spacing:.2px}
    .subtitle{color:var(--muted);font-size:13px}
    .rainbow{height:10px;border-radius:999px;overflow:hidden;display:flex;margin-top:12px;border:1px solid #24304a}
    .rainbow span{flex:1}
    main{max-width:980px;margin:0 auto;padding:20px 16px 40px}
    .card{background:linear-gradient(180deg,#0f1526,#0c1222);border:1px solid var(--border);border-radius:18px;padding:22px;box-shadow:0 16px 36px rgba(0,0,0,.45), inset 0 1px 0 rgba(255,255,255,.03)}
    h2{font-size:22px;margin:0 0 14px}
    label{display:block;font-size:13px;color:var(--muted);margin:12px 0 6px}
    input,button{font:inherit;color:inherit}
    input[type="text"]{
      width:100%;padding:16px 14px;border-radius:14px;
      border:1px solid var(--border);background:#0d1322;color:var(--ink);
      outline:none;font-size:18px;
      box-shadow:0 6px 18px rgba(0,0,0,.15) inset;
    }
    input[type="text"]:focus{border-color:var(--focus);box-shadow:0 0 0 3px rgba(43,111,247,.18), 0 6px 18px rgba(0,0,0,.15) inset}
    .row{display:grid;grid-template-columns:1fr 1fr;gap:14px}
    @media (max-width:800px){.row{grid-template-columns:1fr}}
    .btn{
      display:inline-flex;align-items:center;justify-content:center;gap:8px;min-width:220px;
      padding:14px 18px;border-radius:14px;border:1px solid var(--border);
      background:linear-gradient(180deg,#1a3270,#132457);
      cursor:pointer;font-weight:800;font-size:16px;letter-spacing:.2px
    }
    .btn:hover{filter:brightness(1.08)}
    .muted{color:var(--muted);font-size:14px}
    .flash{margin:12px 0 0;padding:12px 14px;border-radius:12px;border:1px solid rgba(201,162,39,.35);background:rgba(201,162,39,.1)}
    footer{height:20px}
  </style>
</head>
<body>
  <header>
    <div class="header-row">
      {% if show_logo %}<img class="logo" src="{{ logo_url }}" alt="STADIO logo" onerror="this.style.display='none'">{% endif %}
      <div class="title-wrap">
        <h1 class="title">SOIT Annual Project Day — Attendance</h1>
        <div class="subtitle">Centurion STADIO Campus • {{ today }}</div>
      </div>
    </div>
    <div class="rainbow">
      {% for c in colors %}<span style="background: {{ c }}"></span>{% endfor %}
    </div>
  </header>

  <main>
    {{ body|safe }}
  </main>

  <footer></footer>
</body>
</html>'''

INDEX_BODY = r'''
  {% if messages %}
    <div class="flash">{{ messages|join(' ') }}</div>
  {% endif %}
  <section class="card">
    <h2>Check in</h2>
    <form method="post" action="{{ url_for('submit') }}">
      <div class="row">
        <div>
          <label for="name">Name</label>
          <input required id="name" name="name" type="text" placeholder="e.g. Thabo" autocomplete="given-name">
        </div>
        <div>
          <label for="surname">Surname</label>
          <input required id="surname" name="surname" type="text" placeholder="e.g. Ndlovu" autocomplete="family-name">
        </div>
      </div>
      <div class="row" style="margin-top:6px">
        <div>
          <label for="role">Role / Designation</label>
          <input required id="role" name="role" type="text" list="roles" placeholder="Student, Judge, Staff, Visitor">
          <datalist id="roles">
            <option value="Student"></option>
            <option value="Exhibitor"></option>
            <option value="Judge"></option>
            <option value="Staff"></option>
            <option value="Alumni"></option>
            <option value="Visitor"></option>
            <option value="Sponsor"></option>
            <option value="Vendor"></option>
          </datalist>
        </div>
      </div>
      <div style="margin-top:18px;display:flex;gap:12px;align-items:center;justify-content:center">
        <button class="btn" type="submit">Submit</button>
      </div>
    </form>
  </section>
'''

ADMIN_BODY = r'''
  <section class="card">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
      <h2 style="margin:0">Admin dashboard</h2>
      <div>
        <a class="btn" href="{{ url_for('export_csv') }}">Export CSV</a>
        <a class="btn" href="{{ url_for('index') }}">Back to check-in</a>
      </div>
    </div>
    <p class="muted" style="margin:8px 0 12px">Total: {{ rows|length }} {{ 'attendees' if rows|length != 1 else 'attendee' }}</p>
    {% if rows %}
      <table>
        <thead><tr><th>#</th><th>Name</th><th>Surname</th><th>Role</th><th>Captured at</th></tr></thead>
        <tbody>
          {% for r in rows %}
            <tr>
              <td class="muted">{{ loop.index }}</td>
              <td>{{ r['Name'] }}</td>
              <td>{{ r['Surname'] }}</td>
              <td>{{ r['Role'] }}</td>
              <td class="nowrap">{{ r['CapturedAt'] }}</td>
            </tr>
          {% endfor %}
        </tbody>
      </table>
    {% else %}
      <p class="muted">No data yet.</p>
    {% endif %}
    <form method="post" action="{{ url_for('clear') }}" onsubmit="return confirm('Clear all records? This cannot be undone.');" style="margin-top:12px">
      <button class="btn" type="submit" style="background:linear-gradient(180deg,#9d3232,#7c2929)">Clear all</button>
    </form>
  </section>
'''

def ensure_header():
    need_header = not os.path.exists(DATA_FILE) or os.path.getsize(DATA_FILE) == 0
    if need_header:
        with lock, open(DATA_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Name','Surname','Role','CapturedAt','SourceIP'])

def read_rows(limit=None):
    ensure_header()
    rows = []
    with lock, open(DATA_FILE, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    if limit:
        return rows[-limit:][::-1]
    return rows

@app.get('/')
def index():
    today = datetime.datetime.now().strftime('%a, %d %b %Y')
    body = render_template_string(INDEX_BODY, messages=get_flashed_messages())
    return render_template_string(BASE_HTML, body=body, colors=STADIO_COLORS, today=today, logo_url=LOGO_URL, show_logo=SHOW_LOGO)

@app.post('/submit')
def submit():
    name = request.form.get('name','').strip()
    surname = request.form.get('surname','').strip()
    role = request.form.get('role','').strip()
    if not name or not surname or not role:
        flash('Please complete all fields.')
        return redirect(url_for('index'))
    ensure_header()
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    ip = request.headers.get('X-Forwarded-For', request.remote_addr or '')
    with lock, open(DATA_FILE, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([name, surname, role, now, ip])
    flash('Saved. Welcome to Project Day.')
    return redirect(url_for('index'))

@app.get('/admin')
def admin():
    rows = read_rows()
    today = datetime.datetime.now().strftime('%a, %d %b %Y')
    body = render_template_string(ADMIN_BODY, rows=rows)
    return render_template_string(BASE_HTML, body=body, colors=STADIO_COLORS, today=today, logo_url=LOGO_URL, show_logo=SHOW_LOGO)

@app.get('/export.csv')
def export_csv():
    ensure_header()
    return send_file(DATA_FILE, mimetype='text/csv', as_attachment=True, download_name='stadio_attendance.csv')

@app.post('/clear')
def clear():
    ensure_header()
    with lock:
        with open(DATA_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Name','Surname','Role','CapturedAt','SourceIP'])
    flash('All records cleared.')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
