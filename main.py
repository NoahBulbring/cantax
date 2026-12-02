"""Browser UI for CanTax. Runs in the page via PyScript (Python compiled to WebAssembly)."""
from pyodide.ffi import create_proxy
from pyscript import document

from cantax import calculate, fmt, fmt_cents, pct
from tax_data import PROVINCES


def el(id_):
    return document.getElementById(id_)


def number(id_) -> float:
    try:
        return float(el(id_).value)
    except ValueError:
        return 0.0


def populate_provinces():
    sel = el("province")
    for code, prov in sorted(PROVINCES.items(), key=lambda kv: kv[1].name):
        opt = document.createElement("option")
        opt.value = code
        opt.textContent = prov.name
        sel.appendChild(opt)
    sel.value = "ON"


def render(_event=None):
    prov_code = el("province").value
    r = calculate(number("income"), number("deductions"), prov_code, el("payroll").checked)

    el("after-tax").textContent = fmt(r.after_tax)
    el("monthly").textContent = fmt_cents(r.after_tax / 12)
    el("biweekly").textContent = fmt_cents(r.after_tax / 26)
    el("fed-tax").textContent = fmt(r.fed_tax)
    el("prov-tax").textContent = fmt(r.prov_tax)
    el("cpp-ei").textContent = fmt(r.payroll.total)
    el("total-tax").textContent = fmt(r.total_deducted)
    el("avg-rate").textContent = pct(r.avg_rate)
    el("marg-rate").textContent = pct(r.marg_rate)
    el("prov-label").textContent = PROVINCES[prov_code].name + " tax"

    bar = el("split-bar")
    bar.innerHTML = ""
    if r.gross > 0:
        segments = [
            (r.after_tax, "seg-net", "Take-home"),
            (r.fed_tax, "seg-fed", "Federal"),
            (r.prov_tax, "seg-prov", "Provincial"),
            (r.payroll.total, "seg-cpp", "CPP/EI"),
        ]
        for value, cls, label in segments:
            if value <= 0:
                continue
            seg = document.createElement("div")
            seg.className = "seg " + cls
            seg.style.width = f"{value / r.gross * 100}%"
            seg.title = f"{label}: {fmt(value)}"
            bar.appendChild(seg)

    el("brackets").innerHTML = "".join(
        f"<tr><td>{fmt(p.start)} – {fmt(p.end)}</td>"
        f'<td class="num">{pct(p.rate)}</td>'
        f'<td class="num">{fmt(p.amount)}</td>'
        f'<td class="num accent">{fmt(p.tax)}</td></tr>'
        for p in r.fed_pieces
    )


populate_provinces()
handler = create_proxy(render)
for id_ in ("income", "deductions", "province", "payroll"):
    el(id_).addEventListener("input", handler)
render()
el("loading").hidden = True
