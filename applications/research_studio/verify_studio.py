"""Run the optional browser regression against the released data, offline and over HTTP."""

import argparse
import functools
import http.server
import json
import math
import os
import re
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright


STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def verify_page(page, url, screenshot=None):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.locator("#workspace").wait_for(state="visible")
    data = json.loads(page.evaluate("JSON.stringify(window.BIOMORPH_STUDIO)"))
    cells, models = data["cells"], data["models"]
    masks = list(cells[0]["predictions"])
    assert page.locator("#specimen option").count() == len(cells)
    assert page.locator("#cohort-count").inner_text() == str(len(cells))
    assert page.get_by_role("heading", name="Neural digital twin").is_visible()
    if screenshot:
        page.screenshot(path=screenshot, full_page=False)
    current_index = int(page.locator("#specimen").input_value())
    mode = page.locator("#diagnostic-mode")
    mode.select_option("pair")
    other = cells[(current_index+2) % len(cells)]
    page.locator("#reference-neuron").select_option(other["id"])
    pair_rows = page.locator("#diag-body tr")
    assert pair_rows.count() == 2
    assert page.locator("#diag-chart circle").count() == 2
    assert pair_rows.nth(1).locator("th").inner_text() == other["id"]
    for i,c in enumerate((cells[current_index],other)):
        p = c["predictions"]["expression+morphology"][data["default_model"]]
        assert abs(float(pair_rows.nth(i).locator("td").first.inner_text().replace(",", ""))-p["value"]) < .00051
    page.locator("#reveal").uncheck()
    assert [pair_rows.nth(i).locator("td").nth(1).inner_text() for i in range(2)] == ["Hidden","Hidden"]
    mode.select_option("residual")
    assert f"{len(cells)-1} held-out neurons" in page.locator("#diag-note").inner_text()
    page.locator("#reveal").check()
    ranked = sorted(cells,key=lambda c:(-abs(c["predictions"]["expression+morphology"][data["default_model"]]["value"]-c["measured"]),c["id"]))
    page.locator("#error-page").select_option("1")
    row = page.locator("#diag-body tr").first
    assert row.locator("button").inner_text() == ranked[12]["id"]
    for j,m in enumerate(models):
        delta = ranked[12]["predictions"]["expression+morphology"][m["id"]]["value"]-ranked[12]["measured"]
        assert abs(float(row.locator("td").nth(j).inner_text().replace(",",""))-delta)<.00051
    row.locator("button").click()
    assert cells[int(page.locator("#specimen").input_value())]["id"] == ranked[12]["id"]
    page.locator("#specimen").select_option(str(current_index))
    mode.select_option("ablation")
    diagnostics = page.locator("#diag-body tr")
    assert diagnostics.count() == 4
    for i, key in enumerate(["expression+morphology","expression","morphology","none"]):
        value = cells[current_index]["predictions"][key][data["default_model"]]["value"]
        assert abs(float(diagnostics.nth(i).locator("td").first.inner_text().replace(",", "")) - value) < .00051
    page.locator("#diagnostic-mode").select_option("coverage")
    for i, model in enumerate(models):
        hits = sum(c["predictions"]["expression+morphology"][model["id"]]["low"] <= c["measured"] <=
                   c["predictions"]["expression+morphology"][model["id"]]["high"] for c in cells)
        assert diagnostics.nth(i).locator("td").first.inner_text() == f"{hits} / {len(cells)}"
    page.locator("#diag-group").select_option("type")
    page.locator("#reveal").uncheck()
    count = sum(c["annotation"] == cells[current_index]["annotation"] for c in cells) - 1
    assert f"{count} scored neurons" in page.locator("#diag-note").inner_text()
    page.locator("#reveal").check()
    page.locator("#diagnostic-mode").select_option("ablation")
    rows = page.locator("#comparison-rows tr")
    assert rows.count() == len(models)
    assert page.locator("#sweep-chart polyline").count() == len(models)
    for i, model in enumerate(models):
        shown = rows.nth(i).locator("td").first.inner_text().replace(",", "")
        expected = cells[current_index]["predictions"]["expression+morphology"][model["id"]]["value"]
        assert abs(float(shown) - expected) < .00051
    page.locator("#sweep-position").fill("0")
    low = rows.all_inner_texts()
    page.locator("#sweep-position").fill("40")
    assert rows.all_inner_texts() != low
    for model in models:
        page.locator("#model").select_option(model["id"])
        page.locator("#model-command").fill("predict")
        page.get_by_role("button", name="Run model").click()
        baseline = page.locator("#model-answer").inner_text()
        expected = cells[current_index]["predictions"]["expression+morphology"][model["id"]]["value"]
        found = re.search(r"Predicted ([\d.,-]+) MΩ", baseline)
        assert found and abs(float(found[1].replace(",", "")) - expected) < .00051
        page.locator("#model-command").fill("predict with Gad1=4")
        page.get_by_role("button", name="Run model").click()
        assert "Edited-input scenario" in page.locator("#model-answer").inner_text()
    page.locator("#model").select_option(data["default_model"])
    page.get_by_role("button", name="Next neuron").click()
    assert int(page.locator("#specimen").input_value()) == (current_index + 1) % len(cells)
    page.get_by_role("button", name="Previous neuron").click()
    for mask in masks:
        for modality in data["modalities"]:
            check = page.get_by_role("checkbox", name="Use " + modality["label"])
            check.set_checked(modality["id"] in mask.split("+"))
        for model in models:
            page.locator("#model").select_option(model["id"])
            prediction = cells[current_index]["predictions"][mask][model["id"]]
            shown = float(page.locator("#prediction").inner_text().split()[0].replace(",", ""))
            assert math.isclose(shown, prediction["value"], abs_tol=.00051)
        assert page.locator("#result-mode").inner_text().startswith(str(0 if mask == "none" else len(mask.split("+"))))
    page.get_by_role("checkbox", name="Reveal recorded target").uncheck()
    assert page.locator("#measured").inner_text() == "Hidden"
    assert page.locator("#error").inner_text() == "Hidden"
    assert page.locator("#recording").is_hidden()
    page.locator("#question").fill("What is the recorded value?")
    page.get_by_role("button", name="Ask", exact=True).click()
    assert "concealed" in page.locator("#answer").inner_text()
    page.locator("#question").fill("What is the prediction interval?")
    page.get_by_role("button", name="Ask", exact=True).click()
    assert data["interval_note"] in page.locator("#answer").inner_text()
    with page.expect_download() as pending:
        page.get_by_role("button", name="Export specimen receipt").click()
    receipt = json.loads(Path(pending.value.path()).read_text(encoding="utf-8"))
    assert "recorded" not in receipt and not receipt["reference_revealed"]
    assert receipt["dataset"]["sha256"] == data["dataset"]["sha256"]
    assert receipt["prediction"] == cells[current_index]["predictions"][receipt["input_mask"]][receipt["model"]]
    page.get_by_role("checkbox", name="Reveal recorded target").check()
    page.locator("#model").select_option(data["default_model"])
    for modality in data["modalities"]:
        page.get_by_role("checkbox", name="Use " + modality["label"]).check()
    page.locator("#current").fill("-50")
    assert "-50" in page.locator("#current-value").inner_text()
    page.locator("#current").fill("0")
    assert "ΔV = 0 mV" in page.locator("#sim-summary").inner_text()
    geometric_records = [i for i, record in enumerate(cells) if record.get("geometry", {}).get("nodes")]
    if geometric_records:
        page.get_by_role("button", name="Inspect a reconstructed neuron").click()
        assert page.locator("#geometry").is_visible()
        page.locator("#angle").fill("90")
        assert page.locator("#angle-value").inner_text() == "90°"
        for i in geometric_records:
            page.locator("#specimen").select_option(str(i))
            assert cells[i]["geometry"]["source_url"] == page.locator("#geometry-source").get_attribute("href")
    sweeps = [i for i, record in enumerate(cells) if record.get("sweep")]
    for i in sweeps:
        page.locator("#specimen").select_option(str(i))
        assert page.locator("#recording").is_visible()
        sweep = cells[i]["sweep"]
        assert sweep["source_url"] == page.locator("#sweep-source").get_attribute("href")
        if all(key in sweep for key in ["baseline_mv", "step_pa", "step_on_ms", "step_off_ms"]):
            full_mask = "+".join(sorted(modality["id"] for modality in data["modalities"]))
            resistance = cells[i]["predictions"][full_mask][data["default_model"]]["value"]
            if resistance > 0:
                assert page.locator("#model-key").is_visible()
                duration = sweep["step_off_ms"] - sweep["step_on_ms"]
                amplitude = .001 * sweep["step_pa"] * resistance
                squared_residuals = []
                for t, voltage in zip(sweep["time_ms"], sweep["voltage_mv"]):
                    elapsed = max(0.0, t - sweep["step_on_ms"])
                    recovery = max(0.0, t - sweep["step_off_ms"])
                    step_voltage = amplitude * (1.0 - math.exp(-min(elapsed, duration)/20.0))
                    modeled = sweep["baseline_mv"] + step_voltage * math.exp(-recovery/20.0)
                    squared_residuals.append((modeled - voltage)**2)
                expected = math.sqrt(sum(squared_residuals)/len(squared_residuals))
                note = page.locator("#sweep-note").inner_text()
                match = re.search(r"RMSE over the displayed samples: ([\d,.]+) mV", note)
                assert match and math.isclose(float(match[1].replace(",", "")), expected, abs_tol=.00051)
        page.get_by_role("checkbox", name="Reveal recorded target").uncheck()
        assert page.locator("#recording").is_hidden()
        page.get_by_role("checkbox", name="Reveal recorded target").check()
    page.get_by_role("link", name="Benchmarks", exact=True).click()
    for mask in masks:
        page.locator("#bench-mask").select_option(mask)
        assert page.locator("#bench-body tr").count() == len(models)
    page.get_by_role("link", name="Evidence", exact=True).click()
    assert data["dataset"]["sha256"] in page.locator("#dataset-record").inner_text()
    assert page.locator("#source-link").get_attribute("href") == data["dataset"]["url"]
    page.go_back()
    assert page.get_by_role("heading", name="Benchmarks", exact=True).is_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("link", name="Explorer", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator("#specimen").select_option(str(len(cells) - 1))
    assert page.locator("#prediction").is_visible()
    assert not errors, errors
    return {
        "cells": len(cells), "masks": len(masks), "models": len(models),
        "geometry_examples": len(geometric_records), "sweeps": len(sweeps),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", type=Path, help="Optional desktop viewport screenshot")
    parser.add_argument("--browser", type=Path, help="Chromium or Chrome executable")
    args = parser.parse_args()
    local_chrome = Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe"
    executable = args.browser or (local_chrome if local_chrome.is_file() else None)
    handler = functools.partial(QuietHandler, directory=ROOT)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright, tempfile.TemporaryDirectory() as downloads:
                with playwright.chromium.launch(executable_path=executable, downloads_path=downloads,
                                                args=["--disable-gpu"]) as browser:
                    for scheme, url in [
                        ("file", (STUDIO / "index.html").as_uri()),
                        ("http", f"http://127.0.0.1:{server.server_port}/applications/research_studio/"),
                    ]:
                        page = browser.new_page(viewport={"width": 1400, "height": 960}, accept_downloads=True)
                        result = verify_page(page, url, args.screenshot if scheme == "file" else None)
                        print(json.dumps({"browser": browser.version, "scheme": scheme, **result}))
                        page.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
