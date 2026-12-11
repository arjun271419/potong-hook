from flask import Flask, request, send_file, render_template
import os
from moviepy import VideoFileClip

app = Flask(__name__)
os.makedirs("uploads", exist_ok=True)
os.makedirs("hasil", exist_ok=True)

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
        return "Video tidak ada, Bos!"
    path = os.path.join("uploads", file.filename)
    file.save(path)

    clip = VideoFileClip(path)
    durasi = clip.duration

    hasil_files = []
    for i in range(jumlah_hook):
        start = i * durasi_hook
        end = min(start + durasi_hook, durasi)
        if start >= durasi:
            break
        potong = clip.subclipped(start, end)
        out = os.path.join("hasil", f"hook_{i+1}_{kategori}_{durasi_hook}detik.mp4")
        potong.write_videofile(out, codec="libx264", audio_codec="aac", logger=None)
        hasil_files.append(out)

    clip.close()

    links = f"<h2>Selesai Bos! Jadi {len(hasil_files)} Video!</h2>"
    for f in hasil_files:
        nama = os.path.basename(f)
        links += f'<p><a href="/download/{nama}">{nama}</a></p>'
    links += '<p><a href="/">Kembali</a></p>'
    return links

@app.route("/download/<nama>")
def download(nama):
    return send_file(os.path.join("hasil", nama), as_attachment=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)