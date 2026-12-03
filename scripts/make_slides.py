#!/usr/bin/env python3
"""Generate the AIana project presentation with speaker notes on every slide."""
from pathlib import Path
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "slides" / "AIana_Slides.pptx"
PIPELINE = ROOT / "docs" / "architecture" / "pipeline.png"
ENROLLMENT = ROOT / "docs" / "architecture" / "enrollment.png"

NAVY = RGBColor(25, 45, 75)
BLUE = RGBColor(50, 105, 165)
PALE_BLUE = RGBColor(225, 238, 250)
PURPLE = RGBColor(120, 84, 165)
PALE_PURPLE = RGBColor(238, 228, 248)
GREEN = RGBColor(45, 125, 85)
PALE_GREEN = RGBColor(225, 242, 231)
GOLD = RGBColor(182, 125, 32)
PALE_GOLD = RGBColor(255, 244, 215)
INK = RGBColor(42, 52, 65)
MUTED = RGBColor(95, 108, 122)
WHITE = RGBColor(255, 255, 255)
BG = RGBColor(248, 250, 252)
RED = RGBColor(170, 45, 45)

SW, SH = Inches(13.333), Inches(7.5)


def _append_styled_text(paragraph, text, size, color, bold):
    for part in re.split(r"(AIana)", text):
        if not part:
            continue
        if part == "AIana":
            runs = (("AI", True), ("ana", bold))
        else:
            runs = ((part, bold),)
        for value, is_bold in runs:
            run = paragraph.add_run()
            run.text = value
            run.font.name = "Georgia" if value == "AI" else "Aptos"
            run.font.size = Pt(size)
            run.font.bold = is_bold
            run.font.color.rgb = color


def _set_background(slide, color=BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _text(slide, text, x, y, w, h, size=22, color=INK, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.03)
    frame.margin_right = Inches(0.03)
    frame.margin_top = Inches(0.02)
    frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    _append_styled_text(paragraph, text, size, color, bold)
    return shape


def _bullet_list(slide, lines, x=0.95, y=1.55, w=11.4, h=4.9, size=23):
    if len(lines) > 5:
        raise ValueError("Slides must have no more than five bullets")
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.05)
    frame.margin_right = Inches(0.05)
    frame.margin_top = Inches(0.05)
    frame.margin_bottom = Inches(0.05)
    frame.vertical_anchor = MSO_ANCHOR.TOP
    for index, text in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.clear()
        paragraph.level = 0
        paragraph.space_after = Pt(19)
        _append_styled_text(paragraph, f"•  {text}", size, INK, False)
    return shape


def _notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def _new_slide(prs, title, number):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_background(slide)
    top_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, SW, Inches(0.13)
    )
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = BLUE
    _text(slide, title, 0.75, 0.34, 11.8, 0.65, 29, NAVY, True)
    _text(slide, f"AIana  |  Group 3                                      {number:02d}", 0.75, 7.06, 11.8, 0.25, 10, MUTED)
    return slide


def _card(slide, x, y, w, h, title, detail, fill, accent):
    box = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.color.rgb = accent
    box.line.width = Pt(1.4)
    _text(slide, title, x + 0.12, y + 0.12, w - 0.24, 0.43, 18, accent, True, PP_ALIGN.CENTER)
    _text(slide, detail, x + 0.16, y + 0.58, w - 0.32, h - 0.68, 15, INK, False, PP_ALIGN.CENTER)
    return box


def _add_diagram(slide, image_path, max_height=5.95, y=1.0, fill_area=False):
    if not fill_area:
        shape = slide.shapes.add_picture(str(image_path), 0, Inches(y), height=Inches(max_height))
        shape.left = int((SW - shape.width) / 2)
        return

    shape = slide.shapes.add_picture(str(image_path), 0, 0)
    original_width, original_height = shape.width, shape.height
    max_width = SW - Inches(0.25)
    max_height_emu = Inches(max_height)
    scale = min(max_width / original_width, max_height_emu / original_height)
    shape.width = int(original_width * scale)
    shape.height = int(original_height * scale)
    shape.left = int((SW - shape.width) / 2)
    shape.top = Inches(y) + int((max_height_emu - shape.height) / 2)


def _add_table(slide, x, y, w, h, rows, col_widths=None, font_size=19):
    table_shape = slide.shapes.add_table(
        len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)
    )
    table = table_shape.table
    if col_widths:
        for column, width in zip(table.columns, col_widths):
            column.width = Inches(width)
    for row_index, row in enumerate(rows):
        for col_index, text in enumerate(row):
            cell = table.cell(row_index, col_index)
            cell.text = text
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if row_index == 0 else WHITE
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.LEFT
                for run in paragraph.runs:
                    run.font.name = "Aptos"
                    run.font.size = Pt(font_size if row_index else font_size - 1)
                    run.font.bold = row_index == 0
                    run.font.color.rgb = WHITE if row_index == 0 else INK
    return table_shape


def build_slides(output=OUTPUT):
    prs = Presentation()
    prs.slide_width = SW
    prs.slide_height = SH
    blank = prs.slide_layouts[6]

    # 1. Title
    slide = prs.slides.add_slide(blank)
    _set_background(slide, NAVY)
    accent = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(1.0), Inches(0.16), Inches(5.3)
    )
    accent.fill.solid()
    accent.fill.fore_color.rgb = RGBColor(89, 190, 210)
    _text(slide, "AIana:\nAdaptive Gesture Glove", 1.35, 1.55, 10.4, 1.8, 38, WHITE, True)
    _text(slide, "AI2002 Artificial Intelligence  |  Fall 2026", 1.4, 4.0, 10.5, 0.5, 22, RGBColor(220, 232, 244))
    _text(slide, "FAST-NUCES Islamabad  |  Path B (Hardware)  |  Group 3", 1.4, 4.65, 10.5, 0.45, 19, WHITE)
    _text(slide, "24i-3060  ·  24i-3062  ·  24i-3081", 1.4, 5.22, 10.5, 0.4, 18, RGBColor(220, 232, 244))
    _notes(slide, "Introduce the project and team, then preview the glove-to-action workflow.")

    # 2. Problem
    slide = _new_slide(prs, "The communication problem", 2)
    _bullet_list(slide, [
        "People with limited speech or mobility need ways to talk during video calls.",
        "Speech and keyboard interfaces can be difficult to use in these situations.",
        "Fixed gesture vocabularies may not match a person's comfortable movements.",
        "A personalized glove can map gestures to speech and laptop control.",
    ])
    _notes(slide, "Explain how gesture-to-speech and laptop control address communication barriers in video calls.")

    # 3. Motivation
    slide = _new_slide(prs, "Who AIana is for", 3)
    _bullet_list(slide, [
        "People with limited speech or mobility, including after stroke or with ALS or cerebral palsy.",
        "People who need to speak with family, colleagues, or services on video calls.",
        "A personal gesture vocabulary can reflect comfortable hand movements.",
        "Hands-free scrolling and shortcuts provide additional laptop control.",
    ])
    _notes(slide, "Describe the audience and the communication situations the design addresses.")

    # 4. Solution
    slide = _new_slide(prs, "Our solution: teach, recognize, respond", 4)
    _bullet_list(slide, [
        "AIana turns user-taught gestures into video-call speech and laptop actions.",
        "Open-hand and fist calibration adapt flex readings to each user.",
        "Five examples per gesture create a personal nearest-prototype model.",
        "Rejection, debounce, and confirmation gates control when actions fire.",
    ])
    _notes(slide, "Describe the user workflow: calibrate, enroll, recognize, then speak or run a laptop action.")

    # 5. Pipeline
    slide = _new_slide(prs, "How it works: the pipeline", 5)
    _add_diagram(slide, PIPELINE, max_height=5.95, y=1.02, fill_area=True)
    _notes(slide, "Walk along the diagram: raw sensors, serial stream, overlapping 2-second windows, 64-step resampling, per-user normalization, features, prototype matching, rejection, debounce, then speech or an action.")

    # 6. AI/ML
    slide = _new_slide(prs, "AI/ML technique: few-shot prototypes", 6)
    colors = [(PALE_BLUE, BLUE), (PALE_PURPLE, PURPLE), (PALE_PURPLE, PURPLE), (PALE_GOLD, GOLD)]
    labels = [
        ("Window", "64 steps\n11 channels"),
        ("Features", "8 segment means\n+ channel std"),
        ("Prototype", "Nearest class\ncentre"),
        ("Confidence", "Softmax +\nreject rules"),
    ]
    x_positions = [0.85, 3.95, 7.05, 10.15]
    for i, ((title, detail), (fill, accent)) in enumerate(zip(labels, colors)):
        _card(slide, x_positions[i], 2.1, 2.35, 1.75, title, detail, fill, accent)
        if i < len(labels) - 1:
            arrow = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, Inches(x_positions[i] + 2.43), Inches(2.72), Inches(0.55), Inches(0.42)
            )
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = MUTED
            arrow.line.color.rgb = MUTED
    _bullet_list(slide, [
        "Five examples create a class prototype; no neural-network training is required.",
        "Confidence compares known classes; distance and idle rules reject unfamiliar input.",
    ], y=4.45, h=1.55, size=21)
    _notes(slide, "Explain that segment means preserve coarse timing, per-channel standard deviation describes motion, and softmax ranks the enrolled class distances.")

    # 7. Enrollment
    slide = _new_slide(prs, "Teaching a gesture and checking conflicts", 7)
    _add_diagram(slide, ENROLLMENT, max_height=5.75, y=0.98)
    _notes(slide, "The conflict checker uses normalized feature vectors, prototype similarity, and votes from examples that resemble a competing class. A warning is advisory: the user can keep, re-teach, or discard.")

    # 8. Hardware
    slide = _new_slide(prs, "Hardware: sensing and data path", 8)
    _bullet_list(slide, [
        "ESP32 reads five flex sensors and the MPU6050 at 50 Hz.",
        "Each flex sensor uses a 10 kΩ voltage divider on ADC1 GPIO 32, 33, 34, 35, or 36.",
        "MPU6050 connects over I²C: SDA GPIO 25, SCL GPIO 26, address 0x68.",
        "USB serial at 115200 baud carries five flex and six IMU channels.",
        "The laptop normalizes and recognizes the incoming sensor windows.",
    ], size=21)
    _notes(slide, "Explain each component's role, the ADC1 voltage-divider inputs, the I2C wiring, and the raw readings sent to the laptop.")

    # 9. Implementation
    slide = _new_slide(prs, "Implementation: app, speech, and actions", 9)
    _bullet_list(slide, [
        "Terminal menu: calibrate, teach five examples, list/delete, live, speech test.",
        "CSV recordings convert to per-user normalized 64 × 11 windows in NPZ.",
        "Profiles store the normalizer, prototype examples, and gesture/action map.",
        "Offline TTS routes through BlackHole (macOS) or VB-CABLE (Windows).",
        "Scroll and shortcut actions are supported; risky close-window needs confirm/cancel.",
    ], size=21)
    _notes(slide, "Explain the app menu, per-user profile, virtual microphone selection, and confirmation flow for risky shortcuts.")

    # 10. Testing
    slide = _new_slide(prs, "What we have tested", 10)
    _bullet_list(slide, [
        "60 automated software tests pass; lint passes in the latest full check.",
        "Coverage includes reader/windowing, calibration, recognition, enrollment, and profiles.",
        "Temporary CSV fixtures, synthetic sources, and mocked audio/action functions exercise app paths.",
    ])
    _notes(slide, "Give the software test count and summarize the code paths covered by automated checks.")

    # 11. Results
    slide = _new_slide(prs, "Results: public baseline vs. glove results", 11)
    _add_table(slide, 0.75, 1.45, 5.6, 3.3, [
        ["SignSpeak public dataset", "Accuracy"],
        ["kNN", "82.7%"],
        ["SVM", "90.5%"],
        ["Random Forest", "94.9%"],
    ], col_widths=[3.7, 1.9], font_size=20)
    _text(slide, "5-fold evaluation; no person IDs.\nPublic dataset only — not our glove.", 0.9, 4.85, 5.3, 0.8, 17, MUTED, False, PP_ALIGN.CENTER)
    placeholder = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.75), Inches(1.8), Inches(5.7), Inches(2.0)
    )
    placeholder.fill.solid()
    placeholder.fill.fore_color.rgb = PALE_GOLD
    placeholder.line.color.rgb = GOLD
    _text(slide, "AIana real-glove metrics", 7.05, 2.05, 5.1, 0.45, 21, NAVY, True, PP_ALIGN.CENTER)
    _text(slide, "[TO FILL WITH REAL GLOVE DATA]", 7.0, 2.65, 5.2, 0.7, 19, RED, True, PP_ALIGN.CENTER)
    _text(slide, "LOPO • 1/3/5-shot • false activations • latency", 6.75, 4.2, 5.8, 0.65, 17, MUTED, False, PP_ALIGN.CENTER)
    _notes(slide, "The three percentages are the supplied SignSpeak public-dataset baselines under five-fold evaluation. The dataset has no participant IDs. None of these values measures our glove; all AIana real-data metrics remain unfilled.")

    # 12. Limitations
    slide = _new_slide(prs, "Limitations and responsible scope", 12)
    _bullet_list(slide, [
        "No real glove recordings yet; one hardware prototype and no evaluated volunteer cohort.",
        "Healthy volunteers only; no clinical claims and no evaluation with patients.",
        "Fixed windows and no onset detector; dynamic-sign coverage is unproven.",
        "Sensor drift and re-wear may require recalibration and new enrollment examples.",
        "Live-call audio, latency, false triggers, and unseen-user accuracy are unknown.",
    ], size=21)
    _notes(slide, "Be explicit that the project has not been tested on real users or with any clinical population. Distinguish intended goals from validated results.")

    # 13. Conclusion and future work
    slide = _new_slide(prs, "Conclusion and next steps", 13)
    _bullet_list(slide, [
        "The software path supports per-user enrollment, recognition, rejection, and actions.",
        "Complete the hardware bring-up and verify sensor streaming.",
        "Collect consented healthy-volunteer data and evaluate unseen users and personalization.",
        "Measure latency and idle false activations in video calls.",
    ], size=21)
    _notes(slide, "Summarize the implemented software workflow and outline data collection, evaluation, and live-call measurement as next steps.")

    # 14. Demo
    slide = _new_slide(prs, "Demo", 14)
    _bullet_list(slide, [
        "Calibrate open hand and fist.",
        "Teach idle, hello, scroll-down, and close-window.",
        "Speak into Meet and demonstrate scrolling.",
        "Cancel, then confirm the risky action on a harmless window.",
    ], size=22)
    _notes(slide, "Run the five-minute demo: calibration, teaching, speech into a Meet call, scrolling, and a risky action that is first cancelled and then confirmed on a harmless window.")

    # 15. Q&A
    slide = prs.slides.add_slide(blank)
    _set_background(slide, NAVY)
    _text(slide, "Thank you", 1.0, 2.2, 11.3, 0.9, 42, WHITE, True, PP_ALIGN.CENTER)
    _text(slide, "Questions & discussion", 1.0, 3.3, 11.3, 0.7, 27, RGBColor(210, 230, 242), False, PP_ALIGN.CENTER)
    _text(slide, "AIana  |  Group 3", 1.0, 5.4, 11.3, 0.4, 18, RGBColor(210, 230, 242), False, PP_ALIGN.CENTER)
    _notes(slide, "Invite questions and direct the discussion to the testing and planned-measurement details.")

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(output)
    print(f"Wrote {output} ({len(prs.slides)} slides)")


def main():
    build_slides()


if __name__ == "__main__":
    main()
