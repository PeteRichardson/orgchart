import os
import subprocess
from flask import Flask, render_template, request, send_file, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "dev-only-secret"
)  # for flash messages

OUT_PNG = "/tmp/org.png"

DEFAULT_DOT = r"""digraph Org {
  rankdir=BT;
  node [shape=box, style="rounded,filled", fillcolor="#f8f9fa"];
  edge [arrowhead=none];

  Alice [label=<<B>Alice</B><BR/>CEO>];
  Bob   [label=<<B>Bob</B><BR/>VP Eng>];
  Carol [label=<<B>Carol</B><BR/>VP Sales>];
  Dave  [label=<<B>Dave</B><BR/>Eng Manager>];

  Bob   -> Alice;
  Carol -> Alice;
  Dave  -> Bob;
}
"""


def run_dot(dot_source: str) -> None:
    # Run Graphviz dot, feed DOT on stdin, write PNG to OUT_PNG
    # We keep it minimal; in a real service you might add timeouts/limits.
    p = subprocess.run(
        ["dot", "-Tpng", "-o", OUT_PNG],
        input=dot_source.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", errors="replace")
        raise RuntimeError(err)


@app.get("/")
def index():
    has_image = os.path.exists(OUT_PNG)
    # Cache-bust image URL so browser refreshes after generating a new one
    image_url = (
        url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}" if has_image else None
    )
    return render_template("index.html", dot_text=DEFAULT_DOT, image_url=image_url)


@app.post("/process")
def process():
    dot_text = request.form.get("dot_text", "")
    try:
        run_dot(dot_text)
    except Exception as e:
        flash(f"dot failed: {e}")
        # Re-render with user's text so they can fix it
        return render_template("index.html", dot_text=dot_text, image_url=None), 400

    return redirect(url_for("result"))


@app.get("/result")
def result():
    has_image = os.path.exists(OUT_PNG)
    image_url = (
        url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}" if has_image else None
    )
    # Keep the last submitted DOT around by not resetting it; simplest is to show default again.
    # If you want the textarea to keep user DOT after redirect, use query params or server-side storage.
    return render_template("index.html", dot_text=DEFAULT_DOT, image_url=image_url)


@app.get("/image")
def image():
    if not os.path.exists(OUT_PNG):
        return ("No image generated yet.", 404)
    return send_file(OUT_PNG, mimetype="image/png", conditional=True)


@app.get("/download")
def download():
    if not os.path.exists(OUT_PNG):
        return ("No image generated yet.", 404)
    return send_file(
        OUT_PNG,
        mimetype="image/png",
        as_attachment=True,
        download_name="orgchart.png",
        conditional=True,
    )


if __name__ == "__main__":
    # 0.0.0.0 so it's reachable outside the container
    app.run(host="0.0.0.0", port=8000, debug=False)
