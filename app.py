from flask import Flask, request, jsonify, send_file, render_template
import os, threading, uuid, re
from moviepy import VideoFileClip
import whisper

app = Flask(__name__)
os.makedirs("uploads", exist_ok=True)
os.makedirs("hasil", exist_ok=True)
JOBS = {}
model = whisper.load_model("tiny")

KATA_HOOK = ["kenapa","mengapa","jangan","rahasia","ternyata","bikin kaget","jangan sampai","salah","bahaya","coba bayangkan","tahukah","pasti","cuma sedikit","yang tidak","kebanyakan orang"]

def skor_hook(teks):
    t = teks.lower()
    skor = 0
    if "?" in t: skor += 5
    for k in KATA_HOOK:
        if k in t: skor += 3
    if len(t.split()) > 8: skor += 1
    if re.search(r"\d+", t): skor += 2
    return skor

def kerjain(job_id, path, durasi_hook, jumlah_hook):
    try:
        clip = VideoFileClip(path)
        # 1. Transkrip
        JOBS[job_id]["status"] = "transkrip - lagi dengerin omongan..."
        hasil = model.transcribe(path, language="id", fp16=False)
        segs = hasil["segments"]
        # 2. Kasih skor tiap kalimat
        calon = []
        for s in segs:
            skor = skor_hook(s["text"])
            calon.append({"start": s["start"], "text": s["text"], "skor": skor})
        calon.sort(key=lambda x: x["skor"], reverse=True)
        # 3. Ambil yang paling penasaran, jangan dempetan
        dipilih = []
        for c in calon:
            if c["skor"] < 3: continue
            if any(abs(c["start"] - d["start"]) < durasi_hook for d in dipilih):
                continue
            dipilih.append(c)
            if len(dipilih) >= jumlah_hook: break
        # Kalo kurang, ambil dari awal
        if len(dipilih) < jumlah_hook:
            for s in segs:
                if len(dipilih) >= jumlah_hook: break
                if any(abs(s["start"] - d["start"]) < durasi_hook for d in dipilih): continue
                dipilih.append({"start": s["start"], "text": s["text"], "skor": 0})
        dipilih.sort(key=lambda x: x["start"])
        JOBS[job_id]["total"] = len(dipilih)
        JOBS[job_id]["daftar"] = [{"start": round(d["start"],1), "text": d["text"][:80]} for d in dipilih]
        # 4. Potong di titik hook-nya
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
