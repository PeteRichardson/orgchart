import os
import subprocess
import csv
from flask import Flask, render_template, request, send_file, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "dev-only-secret"
)  # for flash messages

OUT_PNG = "/tmp/org.png"

CSV_PATH = os.path.join(os.path.dirname(__file__), "org.csv")


def read_org_csv(path: str = CSV_PATH) -> list[dict[str, str]]:
    """Read org.csv with headers Name, Title, Reports To (case-insensitive) and return rows."""
    rows: list[dict[str, str]] = []

    if not os.path.exists(path):
        return rows

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            name = (r.get("Name") or r.get("name") or "").strip()
            title = (r.get("Title") or r.get("title") or "").strip()
            reports_to = (
                r.get("Reports To") or r.get("reports to") or r.get("ReportsTo") or ""
            ).strip()
            if not name and not title and not reports_to:
                continue
            rows.append({"name": name, "title": title, "reports_to": reports_to})

    return rows


def dot_escape(s: str) -> str:
    """
    Escape text for safe use inside DOT quoted strings and HTML-like labels.
    """
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def generate_dot_from_table(rows: list[dict[str, str]]) -> str:
    """
    Generate DOT text from Org Table rows.

    Each row dict must contain:
      - name
      - title
      - reports_to
    """

    dot = ""

    # 1. Static header
    dot += """digraph Org {
    rankdir=BT;
    ranksep=1.0;
    nodesep=0.6;
    edge [arrowhead=none];

    node [
        shape=box,
        style="rounded,filled",
        fillcolor="#f8f9fa"
    ];

"""

    # 2. Node definitions
    for r in rows:
        name = r.get("name", "").strip()
        title = r.get("title", "").strip()

        if not name:
            continue

        # Allow multi-line titles (split by newline)
        title_lines = [t.strip() for t in title.splitlines() if t.strip()]
        title_html = "<BR/>".join(dot_escape(t) for t in title_lines)

        label = f"<<B>{dot_escape(name)}</B>"
        if title_html:
            label += f"<BR/>{title_html}"
        label += ">"

        dot += f'    "{dot_escape(name)}" [label={label}];\n'

    dot += "\n"

    # 3. Edge definitions
    for r in rows:
        name = r.get("name", "").strip()
        reports_to = r.get("reports_to", "").strip()

        if not name or not reports_to:
            continue

        dot += f'    "{dot_escape(name)}" -> "{dot_escape(reports_to)}";\n'

    # 4. Footer
    dot += "}\n"

    return dot


DEFAULT_DOT = r"""digraph Org {
    rankdir=BT;
    ranksep=1.0;
    nodesep=0.6;
    edge [arrowhead=none];

    node [
        shape=box,
        style="rounded,filled",
        fillcolor="#f8f9fa"
    ];

    Start [label=<<B>Add org data to the table</B><BR/><BR/><FONT POINT-SIZE="10">[^_^]<BR/>/|\\<BR/>/ \\<BR/></FONT>>];

    Hint [label=<<B>Tip</B><BR/>'Reports To' can be empty>];

    Hint -> Start;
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
    image_url = (
        url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}" if has_image else None
    )

    rows = read_org_csv()
    dot_text = generate_dot_from_table(rows) if rows else DEFAULT_DOT

    # (optional) flash diagnostics if you added them earlier
    # if LAST_CSV_DIAG:
    #     flash(LAST_CSV_DIAG)

    return render_template(
        "index.html",
        dot_text=dot_text,
        image_url=image_url,
        rows=rows,
    )


@app.post("/process")
def process():
    # 1. Read rows from the editable table
    names = request.form.getlist("name")
    titles = request.form.getlist("title")
    reports = request.form.getlist("reports_to")

    rows: list[dict[str, str]] = []
    for i in range(max(len(names), len(titles), len(reports))):
        name = (names[i] if i < len(names) else "").strip()
        title = (titles[i] if i < len(titles) else "").strip()
        reports_to = (reports[i] if i < len(reports) else "").strip()

        # skip fully empty rows
        if not name and not title and not reports_to:
            continue

        rows.append(
            {
                "name": name,
                "title": title,
                "reports_to": reports_to,
            }
        )

    if not rows:
        dot_text = DEFAULT_DOT
        flash("No rows found in Org Table.")
    else:
        # 2. Generate DOT from the table
        dot_text = generate_dot_from_table(rows)

    # 3. Run Graphviz
    try:
        run_dot(dot_text)
    except Exception as e:
        flash(f"dot failed: {e}")
        return render_template(
            "index.html",
            dot_text=dot_text,
            image_url=None,
            rows=rows,
        ), 400

    # 4. Show result
    has_image = os.path.exists(OUT_PNG)
    image_url = (
        url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}" if has_image else None
    )

    return render_template(
        "index.html",
        dot_text=dot_text,
        image_url=image_url,
        rows=rows,
    )


@app.post("/process_auto")
def process_auto():
    dot_text = request.form.get("dot_text", "")

    if not dot_text.strip():
        return {"ok": False, "error": "Empty DOT"}, 400

    try:
        run_dot(dot_text)
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400

    return {
        "ok": True,
        "image_url": url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}",
    }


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


@app.post("/reload_csv")
def reload_csv():
    # Re-read CSV from disk
    rows = read_org_csv()

    # Regenerate DOT from CSV
    dot_text = generate_dot_from_table(rows) if rows else DEFAULT_DOT

    # Re-render image (best effort)
    image_url = None
    if dot_text.strip():
        try:
            run_dot(dot_text)
            image_url = url_for("image") + f"?v={int(os.path.getmtime(OUT_PNG))}"
        except Exception as e:
            flash(f"dot failed after reload: {e}")

    flash("Reloaded org.csv from disk.")

    return render_template(
        "index.html",
        rows=rows,
        dot_text=dot_text,
        image_url=image_url,
    )


if __name__ == "__main__":
    # 0.0.0.0 so it's reachable outside the container
    app.run(host="0.0.0.0", port=8000, debug=True)
