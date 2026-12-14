from flask import Flask, request, jsonify, send_file, render_template
import os, threading, uuid, json
from moviepy import VideoFileClip
import whisper
from openai import OpenAI

app = Flask(__name__)
os.makedirs("uploads", exist_ok=True)
os.makedirs("hasil", exist_ok=True)
JOBS = {}
model = whisper.load_model("small")
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def cari_hook_pake_gpt(segments, jumlah_hook):
    teks = ""
    for i, s in enumerate(segments):
        teks += f"[{i}] {s['start']:.1f}s: {s['text']}\n"
    prompt = f"""
Kamu ahli konten viral TikTok / Reels ceramah.
Dari transkrip ini, pilih {jumlah_hook} HOOK terbaik yang bikin orang PENASARAN dan GAK BISA SKIP.
Hook bagus = penasaran, konflik, rahasia, kesalahan umum, cerita mengejutkan, pertanyaan tajam.
Jangan pilih basa-basi atau penutup.
Balas HANYA JSON: {{"hooks": [{{"index": 0, "alasan": "..."}}]}}
Transkrip:
{teks[:12000]}
"""
    res = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], temperature=0.3)
    data = json.loads(res.choices[0].message.content)
    hasil = []
    for h in data["hooks"]:
        s = segments[h["index"]]
        hasil.append({"start": s["start"], "text": s["text"], "alasan": h.get("alasan","")})
    return hasil

def kerjain(job_id, path, durasi_hook, jumlah_hook):
    try:
        clip = VideoFileClip(path)
        JOBS[job_id]["status"] = "transkrip - lagi dengerin..."
        hasil = model.transcribe(path, language="id", fp16=False)
        segs = hasil["segments"]
        JOBS[job_id]["status"] = "GPT lagi mikir - nyari hook paling penasaran..."
        dipilih = cari_hook_pake_gpt(segs, jumlah_hook)
        dipilih.sort(key=lambda x: x["start"])
        JOBS[job_id]["total"] = len(dipilih)
        JOBS[job_id]["daftar"] = [{"start": round(d["start"],1), "text": d["text"][:100], "alasan": d.get("alasan","")} for d in dipilih]
        for i, d in enumerate(dipilih):
            start = max(0, d["start"] - 2)
            end = min(clip.duration, start + durasi_hook)
            out = f"hasil/{job_id}_hook{i+1}.mp4"
            potong = clip.subclipped(start, end)
            potong.write_videofile(out, codec="libx264", audio_codec="aac", logger=None)
            JOBS[job_id]["selesai"].append(i+1)
        clip.close()
        JOBS[job_id]["status"] = "selesai"
    except Exception as e:
        JOBS[job_id]["status"] = "gagal"
        JOBS[job_id]["error"] = str(e)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload():
    durasi_hook = int(request.form.get("durasi_hook", 30))
    jumlah_hook = int(request.form.get("jumlah_hook", 3))
    file = request.files.get("video")
    if not file: return jsonify({"error": "Video tidak ada"}), 400
    job_id = str(uuid.uuid4())[:8]
    path = os.path.join("uploads", job_id + ".mp4")
    file.save(path)
    JOBS[job_id] = {"total": jumlah_hook, "selesai": [], "status": "proses", "daftar": []}
    threading.Thread(target=kerjain, args=(job_id, path, durasi_hook, jumlah_hook), daemon=True).start()
    return jsonify({"job_id": job_id})

@app.route("/status/<job_id>")
def status(job_id):
    return jsonify(JOBS.get(job_id, {"total":0,"selesai":[],"status":"tidak ketemu"}))

@app.route("/download/<job_id>/<int:n>")
def download(job_id, n):
    return send_file(f"hasil/{job_id}_hook{n}.mp4", as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
