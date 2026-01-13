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

    "Jane Smith" [label=<<B>Jane Smith</B><BR/>VP Marketing>];
    "Owen Hart" [label=<<B>Owen Hart</B><BR/>Marketing Ops Lead>];
    "Priya Raman" [label=<<B>Priya Raman</B><BR/>Deputy Director>];
    "Victor Okafor" [label=<<B>Victor Okafor</B><BR/>Deputy Director>];
    "Lena Fischer" [label=<<B>Lena Fischer</B><BR/>Director<BR/>Marketing Incentives>];
    "Marcus Bell" [label=<<B>Marcus Bell</B><BR/>Director<BR/>Communications>];
    "Hannah Park" [label=<<B>Tracy Gnadinge</B><BR/>Website Lead>];
    "Rosa Delgado-Lynch" [label=<<B>Rosa Delgado-Lynch</B><BR/>Events Lead>];
     
    "Grace Holloway" [label=<<B>Grace Holloway</B><BR/>Deputy Director<BR/>Marketing Incentives>];
    "Nina Castellano" [label=<<B>Nina Castellano</B><BR/>Sr Marketing Manager>];
    "Ruth Abbott" [label=<<B>Ruth Abbott</B><BR/>Marketing Manager>];
    "Tom Becker" [label=<<B>Tom Becker</B><BR/>Website Design>];
    "Ken Nakamura" [label=<<B>Ken Nakamura</B><BR/>Web Backend Dev>];
    "Ivy Marsh" [label=<<B>Ivy Marsh</B><BR/>Web Frontend Dev>];
    "Claire Dunn" [label=<<B>Claire Dunn</B><BR/>Communications Manager>];
    "Maya Ortiz" [label=<<B>Maya Ortiz</B><BR/>Marketing Manager>];
    "Zoe Lambert" [label=<<B>Zoe Lambert</B><BR/>Marketing Manager>];
    "Ella Montgomery" [label=<<B>Ella Montgomery</B><BR/>Designer>];
    "Paige Whitman" [label=<<B>Paige Whitman</B><BR/>Marketing Manager>];
    "Leo Navarro" [label=<<B>Leo Navarro</B><BR/>Marketing Ops>];
    "Wei Chen" [label=<<B>Wei Chen</B><BR/>Marketing Ops>];
    "Amy Foster" [label=<<B>Amy Foster</B><BR/>Marketing Manager>];
    "Tara Whitfield-Morgan" [label=<<B>Tara Whitfield-Morgan</B><BR/>Marketing Manager>];
    "Ryan Gallagher" [label=<<B>Ryan Gallagher</B><BR/>Writer/Editor>];
    "Beth Carver" [label=<<B>Beth Carver</B><BR/>Writer/Editor>];
    "Iris Sullivan" [label=<<B>Iris Sullivan</B><BR/>Social Media Manager>];
    "Noah Pritchard" [label=<<B>Noah Pritchard</B><BR/>Events Manager>];
    
    "Owen Hart"	-> "Jane Smith";
    "Priya Raman" -> "Jane Smith";
    "Victor Okafor" -> "Jane Smith";
    "Lena Fischer" -> "Jane Smith";
    "Marcus Bell" -> "Jane Smith";
    "Hannah Park" -> "Jane Smith";
    "Rosa Delgado-Lynch" -> "Jane Smith";
     
    "Grace Holloway" -> "Lena Fischer";
    "Nina Castellano" -> "Lena Fischer";
    "Ruth Abbott" -> "Lena Fischer";
    "Tom Becker" -> "Hannah Park";
    "Ken Nakamura" -> "Hannah Park";
    "Ivy Marsh" -> "Hannah Park";
    "Claire Dunn" -> "Marcus Bell";
    "Maya Ortiz" -> "Grace Holloway";
    "Zoe Lambert" -> "Grace Holloway";
    "Ella Montgomery" -> "Priya Raman";
    "Paige Whitman" -> "Priya Raman";
    "Leo Navarro" -> "Owen Hart";
    "Wei Chen" -> "Owen Hart";
    "Amy Foster" -> "Nina Castellano";
    "Tara Whitfield-Morgan" -> "Nina Castellano";
    "Ryan Gallagher" -> "Victor Okafor";
    "Beth Carver" -> "Victor Okafor";
    "Iris Sullivan" -> "Victor Okafor";
    "Noah Pritchard" -> "Rosa Delgado-Lynch";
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
    rows = read_org_csv()
    return render_template(
        "index.html", dot_text=DEFAULT_DOT, image_url=image_url, rows=rows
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
        flash("No rows found in Org Table.")
        return render_template(
            "index.html",
            dot_text=DEFAULT_DOT,
            image_url=None,
            rows=[],
        )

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
    app.run(host="0.0.0.0", port=8000, debug=True)
