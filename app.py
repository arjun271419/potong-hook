from flask import Flask, request, jsonify, send_file, render_template
import os, threading, uuid
from moviepy import VideoFileClip

app = Flask(__name__)
os.makedirs("uploads", exist_ok=True)
os.makedirs("hasil", exist_ok=True)

JOBS = {}

def kerjain(job_id, path, durasi_hook, jumlah_hook):
    try:
        clip = VideoFileClip(path)
        durasi = clip.duration
        for i in range(jumlah_hook):
            start = i * durasi_hook
            end = min(start + durasi_hook, durasi)
            if start >= durasi:
                break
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
    kategori = request.form.get("kategori", "Hook")
    durasi_hook = int(request.form.get("durasi_hook", 15))
    jumlah_hook = int(request.form.get("jumlah_hook", 10))
    file = request.files.get("video")
    if not file:
        return jsonify({"error": "Video tidak ada, Bos!"}), 400
    job_id = str(uuid.uuid4())[:8]
    path = os.path.join("uploads", job_id + ".mp4")
    file.save(path)
    JOBS[job_id] = {"total": jumlah_hook, "selesai": [], "status": "proses"}
    threading.Thread(target=kerjain, args=(job_id, path, durasi_hook, jumlah_hook), daemon=True).start()
    return jsonify({"job_id": job_id})

@app.route("/status/<job_id>")
def status(job_id):
    return jsonify(JOBS.get(job_id, {"total": 0, "selesai": [], "status": "tidak ketemu"}))

@app.route("/download/<job_id>/<int:n>")
def download(job_id, n):
    return send_file(f"hasil/{job_id}_hook{n}.mp4", as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
