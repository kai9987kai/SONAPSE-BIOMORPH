"""Rebuild the developer deck with the optional python-pptx presentation library."""
from pathlib import Path
import json
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.33), Inches(7.5)
ink, teal, muted = "153C36", "00766D", "466259"


def label(slide, x, y, w, h, words, size, color=ink, bold=False):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    p = frame.paragraphs[0]
    p.text = words
    p.font.name, p.font.size, p.font.bold = "Aptos", Pt(size), bold
    p.font.color.rgb = RGBColor.from_string(color)
    return shape


def slide(title, subtitle):
    page = prs.slides.add_slide(prs.slide_layouts[6])
    page.background.fill.solid()
    page.background.fill.fore_color.rgb = RGBColor.from_string("F5F7F1")
    label(page, .65, .37, 12, .45, "SONAPSE-BIOMORPH   /   Milestone C", 15, teal, True)
    label(page, .65, 1.02, 12, .8, title, 34, ink, True)
    label(page, .68, 1.95, 11.9, .8, subtitle, 19, muted)
    return page


def block(page, y, heading, body):
    label(page, .72, y, 3.1, .9, heading, 21, teal, True)
    label(page, 4, y, 8.55, 1.1, body, 20)


def main():
    report = json.loads((ROOT / "reports/benchmark.json").read_text(encoding="utf-8"))
    s = slide("Predict a hidden electrical measurement",
              "Inspect how much a neuron's RNA and reconstructed shape reveal about its input resistance.")
    block(s, 3, "Measurements", "512 adult mouse motor-cortex neurons from 211 mice. Each row joins RNA, morphometry and patch clamp by the authors’ cell ID.")
    block(s, 4.45, "Open the studio", "Select 20180103_sample_2. Hide morphology, switch models, then compare the estimate and interval with the recording.")
    label(s, .72, 6.65, 12, .4, "Data adapted from Scala et al. (2020), BICCN, NeuroMorpho.Org and DANDI · CC BY 4.0", 13, muted)
    s = slide("Keep every model on the same mice", "Frozen protocol C1 assigns each mouse to exactly one role per split.")
    block(s, 2.95, "Training", "Fit separate RNA and morphology ridge regressions. Joint ridge and a small tanh network use the same available inputs.")
    block(s, 4.25, "Validation", "Estimate specialist weights from validation errors. Equal and weighted fusion share the same fitted specialists.")
    block(s, 5.55, "Calibration and test", "Estimate residual intervals on calibration mice. Score once on test mice and resample whole test mice for paired intervals.")
    s = slide("Joint ridge leads on the primary split", "Mean absolute error in MΩ across 108 held-out neurons. Shorter bars indicate smaller errors.")
    metrics = report["runs"][0]["metrics"]["expression+morphology"]
    for i, (k, name) in enumerate([("joint","Joint ridge"),("weighted","Weighted specialists"),("equal","Equal specialists"),("mlp","Small neural network"),("prior","Training mean")]):
        v = metrics[k]["mae"]
        y = 2.97 + .61 * i
        label(s,.72,y,3.3,.5,name,17)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(4.05), Inches(y+.11), Inches(v/13), Inches(.28))
        bar.fill.solid()
        bar.fill.fore_color.rgb = RGBColor.from_string(teal if k == "joint" else "78A59B")
        bar.line.fill.background()
        label(s,4.15+v/13,y,1.5,.5,f"{v:.2f}",17)
    label(s,.72,6.52,12,.7,"Adding morphology to expression-only ridge reduced primary MAE by 1.62 MΩ. Its 95% interval spans zero.",16,muted)
    s = slide("Clean reliability weights can amplify noise", "Signed change in MAE when weighting replaces equal fusion. Positive values indicate more error.")
    for i, run in enumerate(report["runs"]):
        clean, noisy = [run["paired_effects"][key]["weighted_minus_equal"]["estimate"] for key in ("expression+morphology","noisy_expression")]
        block(s,2.95+1.02*i,f"Split {run['seed']}",f"{clean:+.2f} MΩ on clean inputs     /     {noisy:+.2f} MΩ with corrupted expression")
    label(s,.72,6.4,12,.7,"The three splits reuse one study. Population-average weights cannot identify a damaged measurement in an individual cell.",17,muted)
    s = slide("Trace a result from the browser to source", "The source directory includes everything needed to inspect predictions and replay the benchmark offline.")
    block(s,2.95,"Reproduce", "Run python -m biomorph verify. The checkpoint, donor splits, scores and 7,875 prediction rows are compared within numerical tolerance.")
    block(s,4.3,"Inspect", "Open reports/study.md for ablations, datasets/manifests for source hashes and biomorph/evidence for historical evidence at exact commits.")
    block(s,5.68,"Extend", "Add a typed input and a measured target with a defensible same-cell join. Freeze a new protocol and preserve the original C1 test panel.")
    prs.save(ROOT / "docs/developer-briefing.pptx")


if __name__ == "__main__":
    main()
