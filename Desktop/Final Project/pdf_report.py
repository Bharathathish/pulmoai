# =============================================================================
# FILE: pdf_report.py
# PURPOSE: Generate a professional PDF diagnostic report after V-Net prediction
#
# HOW IT WORKS:
#   Called from app.py after inference. Takes the prediction result + X-ray
#   image and produces a downloadable PDF report with:
#     - Hospital header + report ID
#     - Patient X-ray image
#     - Diagnosis result + confidence
#     - All 5 class probability bars
#     - Disease description + symptoms + recommendations
#     - Disclaimer footer
#
# INSTALL:
#   pip install reportlab
# =============================================================================

import io
import os
import datetime
import random
import string

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm, cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image as RLImage, KeepTogether
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF
from PIL import Image as PILImage


# =============================================================================
# DISEASE INFORMATION DATABASE
# Clinical info shown in the report for each class
# =============================================================================

DISEASE_INFO = {
    'Bacterial_Pneumonia': {
        'full_name'      : 'Bacterial Pneumonia',
        'description'    : (
            'Bacterial pneumonia is an infection of the lung tissue caused by '
            'bacteria, most commonly Streptococcus pneumoniae. It causes the air '
            'sacs (alveoli) to fill with fluid and pus, making breathing difficult.'
        ),
        'symptoms'       : [
            'High fever (38.5°C or above)',
            'Productive cough with yellow or green mucus',
            'Chest pain when breathing or coughing',
            'Rapid or labored breathing',
            'Fatigue and loss of appetite',
        ],
        'recommendations': [
            'Immediate medical consultation required',
            'Antibiotic therapy as prescribed by a physician',
            'Rest and adequate fluid intake',
            'Follow-up chest X-ray in 4–6 weeks',
            'Hospitalization may be required for severe cases',
        ],
        'urgency'        : 'HIGH',
        'color'          : colors.HexColor('#c0392b'),
    },
    'Viral_Pneumonia': {
        'full_name'      : 'Viral Pneumonia',
        'description'    : (
            'Viral pneumonia is a lung infection caused by viruses such as '
            'influenza, RSV, or adenovirus. It typically presents with bilateral '
            'interstitial infiltrates and is generally milder than bacterial '
            'pneumonia, though it can be serious in vulnerable populations.'
        ),
        'symptoms'       : [
            'Gradual onset of fever and chills',
            'Dry or minimally productive cough',
            'Muscle aches and headache',
            'Shortness of breath and fatigue',
            'Bilateral lung involvement on X-ray',
        ],
        'recommendations': [
            'Medical consultation advised',
            'Antiviral medication if indicated',
            'Rest, fluids, and symptomatic relief',
            'Monitor oxygen saturation closely',
            'Seek emergency care if breathing worsens',
        ],
        'urgency'        : 'MODERATE',
        'color'          : colors.HexColor('#2471a3'),
    },
    'Corona_Virus_Disease': {
        'full_name'      : 'Corona Virus Disease (COVID-19)',
        'description'    : (
            'COVID-19 is a respiratory illness caused by the SARS-CoV-2 virus. '
            'Chest X-rays may show bilateral ground-glass opacities with peripheral '
            'distribution. Severity ranges from mild to critical with acute '
            'respiratory distress syndrome (ARDS).'
        ),
        'symptoms'       : [
            'Fever, cough, and shortness of breath',
            'Loss of taste or smell (anosmia)',
            'Fatigue and body aches',
            'Bilateral ground-glass opacities on imaging',
            'Oxygen saturation may drop rapidly',
        ],
        'recommendations': [
            'Immediate isolation and medical consultation',
            'PCR or antigen test for confirmation',
            'Monitor oxygen saturation (SpO2 > 94%)',
            'Antiviral treatment as directed by physician',
            'Emergency care if SpO2 drops below 90%',
        ],
        'urgency'        : 'HIGH',
        'color'          : colors.HexColor('#d35400'),
    },
    'Tuberculosis': {
        'full_name'      : 'Tuberculosis (TB)',
        'description'    : (
            'Tuberculosis is a serious bacterial infection caused by '
            'Mycobacterium tuberculosis. It primarily affects the lungs and '
            'typically presents with upper lobe infiltrates or cavitation on '
            'chest X-ray. TB is contagious and requires immediate isolation '
            'and long-term antibiotic treatment.'
        ),
        'symptoms'       : [
            'Persistent cough lasting more than 3 weeks',
            'Coughing up blood (haemoptysis)',
            'Night sweats and low-grade fever',
            'Significant unintentional weight loss',
            'Fatigue and chest pain',
        ],
        'recommendations': [
            'Immediate isolation to prevent spread',
            'Sputum culture and TB skin test for confirmation',
            'RNTCP/DOTS treatment program (6–9 months)',
            'Contact tracing for close contacts',
            'Report to public health authorities as required',
        ],
        'urgency'        : 'CRITICAL',
        'color'          : colors.HexColor('#7d3c98'),
    },
    'Normal': {
        'full_name'      : 'Normal — No Disease Detected',
        'description'    : (
            'The chest X-ray analysis indicates no significant pulmonary '
            'abnormalities. Lung fields appear clear with no opacities, '
            'consolidations, or infiltrates. Heart size and mediastinum '
            'appear within normal limits.'
        ),
        'symptoms'       : [
            'No pathological findings detected',
            'Clear lung fields bilaterally',
            'Normal cardiac silhouette',
            'Sharp costophrenic angles',
            'No pleural effusion or pneumothorax',
        ],
        'recommendations': [
            'No immediate medical intervention required',
            'Continue routine annual health check-ups',
            'Maintain healthy lifestyle and avoid smoking',
            'Return if respiratory symptoms develop',
            'Vaccination up to date is recommended',
        ],
        'urgency'        : 'NONE',
        'color'          : colors.HexColor('#1e8449'),
    },
}


# =============================================================================
# HELPER: generate_report_id
# Creates a unique report ID like "LDD-20240315-A3XK"
# =============================================================================

def generate_report_id():
    """Generate a unique report ID for tracking."""
    date_str = datetime.datetime.now().strftime('%Y%m%d')
    rand_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"LDD-{date_str}-{rand_str}"


# =============================================================================
# HELPER: draw_probability_bar
# Draws a colored horizontal bar using ReportLab's Table
# =============================================================================

def make_prob_bar_table(class_names, probabilities, pred_idx, class_colors_hex):
    """
    Build a Table that visually shows probability bars for all 5 classes.

    Args:
        class_names      : List of class name strings
        probabilities    : List of float probabilities (0-100)
        pred_idx         : Index of predicted class (highlighted)
        class_colors_hex : List of hex color strings per class

    Returns:
        reportlab Table object
    """
    bar_data = []

    for i, (name, prob) in enumerate(zip(class_names, probabilities)):
        is_top   = (i == pred_idx)
        name_str = name.replace('_', ' ')
        pct_str  = f"{prob:.1f}%"
        bar_color = colors.HexColor(class_colors_hex[i])

        # Name cell
        name_style = ParagraphStyle(
            'BarName',
            fontSize   = 9,
            fontName   = 'Helvetica-Bold' if is_top else 'Helvetica',
            textColor  = bar_color if is_top else colors.HexColor('#2c3e50'),
            leading    = 12,
        )
        name_para = Paragraph(name_str, name_style)

        # Bar cell — filled rectangle proportional to probability
        bar_width_max = 120   # Max bar width in points
        bar_width     = max(2, bar_width_max * prob / 100)
        bar_height    = 10

        d = Drawing(bar_width_max + 4, bar_height + 2)
        # Background
        bg = Rect(0, 0, bar_width_max, bar_height,
                  fillColor=colors.HexColor('#ecf0f1'),
                  strokeColor=None)
        d.add(bg)
        # Filled portion
        if bar_width > 0:
            fill = Rect(0, 0, bar_width, bar_height,
                        fillColor=bar_color,
                        strokeColor=None)
            d.add(fill)

        # Pct cell
        pct_style = ParagraphStyle(
            'BarPct',
            fontSize  = 9,
            fontName  = 'Helvetica-Bold' if is_top else 'Helvetica',
            textColor = bar_color if is_top else colors.HexColor('#7f8c8d'),
            alignment = TA_RIGHT,
            leading   = 12,
        )
        pct_para = Paragraph(pct_str, pct_style)

        bar_data.append([name_para, d, pct_para])

    table = Table(
        bar_data,
        colWidths = [130, 130, 50],
        rowHeights = [18] * len(bar_data),
    )
    table.setStyle(TableStyle([
        ('VALIGN',      (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING',(0, 0), (-1, -1), 4),
        ('TOPPADDING',  (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING',(0,0), (-1, -1), 2),
        ('BACKGROUND',  (0, 0), (-1, -1), colors.white),
        ('GRID',        (0, 0), (-1, -1), 0, colors.white),
    ]))
    return table


# =============================================================================
# MAIN FUNCTION: generate_pdf_report
# =============================================================================

def generate_pdf_report(
    prediction_result,
    pil_image,
    patient_name = "Anonymous",
    patient_age  = "—",
    patient_id   = "—",
):
    """
    Generate a complete PDF diagnostic report.

    Args:
        prediction_result (dict): Output from predict_image() in app.py
            Keys: predicted_class, display_name, confidence,
                  probabilities, display_names, class_colors, pred_idx
        pil_image    (PIL.Image) : The uploaded chest X-ray image
        patient_name (str)       : Patient name (optional)
        patient_age  (str)       : Patient age (optional)
        patient_id   (str)       : Patient ID (optional)

    Returns:
        bytes: PDF file contents as bytes (ready to send as Flask response)
    """

    # ── Setup ──
    buffer      = io.BytesIO()            # Write PDF to memory, not disk
    report_id   = generate_report_id()
    report_date = datetime.datetime.now().strftime('%d %B %Y, %I:%M %p')
    page_w, page_h = A4                   # 210 × 297 mm

    doc = SimpleDocTemplate(
        buffer,
        pagesize     = A4,
        rightMargin  = 20 * mm,
        leftMargin   = 20 * mm,
        topMargin    = 15 * mm,
        bottomMargin = 15 * mm,
        title        = f"Lung Disease Report — {report_id}",
        author       = "V-Net Lung Disease Detector",
    )

    # ── Colors ──
    DARK_BLUE   = colors.HexColor('#1a252f')
    MED_BLUE    = colors.HexColor('#2980b9')
    LIGHT_GRAY  = colors.HexColor('#f4f6f7')
    MID_GRAY    = colors.HexColor('#7f8c8d')
    BORDER_GRAY = colors.HexColor('#bdc3c7')
    WHITE       = colors.white

    # Get disease class info
    pred_class  = prediction_result['predicted_class']
    disease     = DISEASE_INFO.get(pred_class, DISEASE_INFO['Normal'])
    urgency     = disease['urgency']
    diag_color  = disease['color']
    confidence  = prediction_result['confidence']

    # Urgency color
    urgency_colors = {
        'CRITICAL': colors.HexColor('#922b21'),
        'HIGH'    : colors.HexColor('#c0392b'),
        'MODERATE': colors.HexColor('#d35400'),
        'NONE'    : colors.HexColor('#1e8449'),
    }
    urgency_bg = {
        'CRITICAL': colors.HexColor('#fadbd8'),
        'HIGH'    : colors.HexColor('#fdecea'),
        'MODERATE': colors.HexColor('#fef5e7'),
        'NONE'    : colors.HexColor('#eafaf1'),
    }

    # ── Styles ──
    styles = getSampleStyleSheet()

    style_h1 = ParagraphStyle('H1',
        fontSize=20, fontName='Helvetica-Bold',
        textColor=WHITE, alignment=TA_LEFT, leading=24)

    style_h2 = ParagraphStyle('H2',
        fontSize=13, fontName='Helvetica-Bold',
        textColor=DARK_BLUE, leading=16, spaceAfter=4)

    style_h3 = ParagraphStyle('H3',
        fontSize=10, fontName='Helvetica-Bold',
        textColor=DARK_BLUE, leading=14, spaceAfter=2)

    style_body = ParagraphStyle('Body',
        fontSize=9, fontName='Helvetica',
        textColor=DARK_BLUE, leading=14, alignment=TA_JUSTIFY)

    style_small = ParagraphStyle('Small',
        fontSize=8, fontName='Helvetica',
        textColor=MID_GRAY, leading=12)

    style_center = ParagraphStyle('Center',
        fontSize=9, fontName='Helvetica',
        textColor=MID_GRAY, alignment=TA_CENTER, leading=12)

    style_diag = ParagraphStyle('Diag',
        fontSize=16, fontName='Helvetica-Bold',
        textColor=diag_color, leading=20)

    style_bullet = ParagraphStyle('Bullet',
        fontSize=9, fontName='Helvetica',
        textColor=DARK_BLUE, leading=14,
        leftIndent=12, bulletIndent=0,
        spaceAfter=2)

    # ================================================================
    # BUILD STORY (list of flowables)
    # ================================================================
    story = []

    # ──────────────────────────────────────────────
    # SECTION 1: HEADER BANNER
    # ──────────────────────────────────────────────
    header_data = [[
        Paragraph('<font color="white"><b>LUNG DISEASE DETECTION REPORT</b></font>', style_h1),
        Paragraph(
            f'<font color="#aed6f1" size="8">Report ID: {report_id}<br/>'
            f'Date: {report_date}<br/>'
            f'System: V-Net AI Classifier</font>',
            ParagraphStyle('HeaderRight', fontSize=8, fontName='Helvetica',
                           textColor=colors.HexColor('#aed6f1'),
                           alignment=TA_RIGHT, leading=13)
        )
    ]]
    header_table = Table(header_data, colWidths=[doc.width * 0.6, doc.width * 0.4])
    header_table.setStyle(TableStyle([
        ('BACKGROUND',   (0, 0), (-1, -1), DARK_BLUE),
        ('VALIGN',       (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING',  (0, 0), (-1, -1), 14),
        ('RIGHTPADDING', (0, 0), (-1, -1), 14),
        ('TOPPADDING',   (0, 0), (-1, -1), 14),
        ('BOTTOMPADDING',(0, 0), (-1, -1), 14),
        ('ROUNDEDCORNERS', [6]),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 10))

    # ──────────────────────────────────────────────
    # SECTION 2: PATIENT INFO ROW
    # ──────────────────────────────────────────────
    patient_data = [[
        Paragraph(f'<b>Patient Name</b><br/>{patient_name}',
                  ParagraphStyle('PI', fontSize=9, fontName='Helvetica',
                                 textColor=DARK_BLUE, leading=14)),
        Paragraph(f'<b>Age</b><br/>{patient_age}',
                  ParagraphStyle('PI', fontSize=9, fontName='Helvetica',
                                 textColor=DARK_BLUE, leading=14)),
        Paragraph(f'<b>Patient ID</b><br/>{patient_id}',
                  ParagraphStyle('PI', fontSize=9, fontName='Helvetica',
                                 textColor=DARK_BLUE, leading=14)),
        Paragraph(f'<b>Study Type</b><br/>Chest X-Ray (PA)',
                  ParagraphStyle('PI', fontSize=9, fontName='Helvetica',
                                 textColor=DARK_BLUE, leading=14)),
        Paragraph(f'<b>AI Model</b><br/>V-Net Classifier',
                  ParagraphStyle('PI', fontSize=9, fontName='Helvetica',
                                 textColor=DARK_BLUE, leading=14)),
    ]]
    patient_table = Table(patient_data,
                          colWidths=[doc.width / 5] * 5)
    patient_table.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, -1), LIGHT_GRAY),
        ('BOX',           (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('INNERGRID',     (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING',   (0, 0), (-1, -1), 10),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 10),
        ('TOPPADDING',    (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(patient_table)
    story.append(Spacer(1, 12))

    # ──────────────────────────────────────────────
    # SECTION 3: X-RAY IMAGE + DIAGNOSIS SIDE BY SIDE
    # ──────────────────────────────────────────────

    # Prepare X-ray image
    img_buffer = io.BytesIO()
    xray_gray  = pil_image.convert('L').resize((300, 300))
    xray_gray.save(img_buffer, format='PNG')
    img_buffer.seek(0)
    xray_rl = RLImage(img_buffer, width=65 * mm, height=65 * mm)

    # Urgency badge
    urgency_label = {
        'CRITICAL': 'CRITICAL — Immediate Attention Required',
        'HIGH'    : 'HIGH — Prompt Medical Attention Required',
        'MODERATE': 'MODERATE — Medical Consultation Advised',
        'NONE'    : 'NORMAL — No Action Required',
    }[urgency]

    urgency_style = ParagraphStyle('Urgency',
        fontSize=9, fontName='Helvetica-Bold',
        textColor=urgency_colors.get(urgency, MED_BLUE),
        alignment=TA_CENTER, leading=12)

    # Build diagnosis column content
    diag_col = [
        [Paragraph('PRIMARY DIAGNOSIS', style_h3)],
        [Spacer(1, 4)],
        [Paragraph(disease['full_name'], style_diag)],
        [Spacer(1, 6)],
        [Table([[Paragraph(urgency_label, urgency_style)]],
               colWidths=[doc.width * 0.52],
               style=TableStyle([
                   ('BACKGROUND', (0,0), (-1,-1),
                    urgency_bg.get(urgency, colors.HexColor('#eaf4fb'))),
                   ('BOX', (0,0), (-1,-1), 0.5,
                    urgency_colors.get(urgency, MED_BLUE)),
                   ('TOPPADDING',    (0,0), (-1,-1), 5),
                   ('BOTTOMPADDING', (0,0), (-1,-1), 5),
               ]))],
        [Spacer(1, 10)],
        [Paragraph('AI CONFIDENCE SCORE', style_h3)],
        [Spacer(1, 4)],
        [Paragraph(
            f'<font size="22" color="{diag_color.hexval()}">'
            f'<b>{confidence:.1f}%</b></font>',
            ParagraphStyle('Conf', fontSize=22, fontName='Helvetica-Bold',
                           textColor=diag_color, leading=26))],
        [Spacer(1, 6)],
        [Paragraph(
            'Confidence score reflects the model\'s certainty in this '
            'classification. Scores above 80% indicate high reliability.',
            style_small)],
    ]
    diag_inner = Table(diag_col, colWidths=[doc.width * 0.52])
    diag_inner.setStyle(TableStyle([
        ('LEFTPADDING',  (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING',   (0,0), (-1,-1), 0),
        ('BOTTOMPADDING',(0,0), (-1,-1), 0),
    ]))

    # Combine image + diagnosis in two columns
    main_row = Table(
        [[xray_rl, diag_inner]],
        colWidths=[72 * mm, doc.width - 72 * mm],
    )
    main_row.setStyle(TableStyle([
        ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING',   (0, 0), (-1, -1), 8),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 8),
        ('TOPPADDING',    (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('BOX',           (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('BACKGROUND',    (0, 0), (-1, -1), WHITE),
    ]))
    story.append(main_row)
    story.append(Spacer(1, 12))

    # ──────────────────────────────────────────────
    # SECTION 4: PROBABILITY DISTRIBUTION
    # ──────────────────────────────────────────────
    story.append(Paragraph('CLASS PROBABILITY DISTRIBUTION', style_h2))
    story.append(HRFlowable(width='100%', thickness=0.5,
                             color=BORDER_GRAY, spaceAfter=8))

    # Sort by probability descending
    probs       = prediction_result['probabilities']
    disp_names  = [n.replace(' ', '_') for n in prediction_result['display_names']]
    colors_hex  = prediction_result['class_colors']
    pred_idx    = prediction_result['pred_idx']

    order = sorted(range(len(probs)), key=lambda i: probs[i], reverse=True)
    sorted_names  = [disp_names[i]  for i in order]
    sorted_probs  = [probs[i]       for i in order]
    sorted_colors = [colors_hex[i]  for i in order]
    sorted_pred   = order.index(pred_idx) if pred_idx in order else 0

    prob_table = make_prob_bar_table(
        sorted_names, sorted_probs, sorted_pred, sorted_colors
    )

    # Wrap in a box
    prob_wrap = Table([[prob_table]],
                      colWidths=[doc.width])
    prob_wrap.setStyle(TableStyle([
        ('BOX',           (0,0), (-1,-1), 0.5, BORDER_GRAY),
        ('BACKGROUND',    (0,0), (-1,-1), WHITE),
        ('LEFTPADDING',   (0,0), (-1,-1), 10),
        ('RIGHTPADDING',  (0,0), (-1,-1), 10),
        ('TOPPADDING',    (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(prob_wrap)
    story.append(Spacer(1, 12))

    # ──────────────────────────────────────────────
    # SECTION 5: CLINICAL INFORMATION
    # ──────────────────────────────────────────────
    story.append(Paragraph('CLINICAL INFORMATION', style_h2))
    story.append(HRFlowable(width='100%', thickness=0.5,
                             color=BORDER_GRAY, spaceAfter=8))

    # Description
    story.append(Paragraph('About This Condition', style_h3))
    story.append(Paragraph(disease['description'], style_body))
    story.append(Spacer(1, 10))

    # Symptoms + Recommendations side by side
    sym_items = [Paragraph(f'• {s}', style_bullet)
                 for s in disease['symptoms']]
    rec_items = [Paragraph(f'• {r}', style_bullet)
                 for r in disease['recommendations']]

    # Pad to equal length
    max_len = max(len(sym_items), len(rec_items))
    sym_items += [Paragraph('', style_bullet)] * (max_len - len(sym_items))
    rec_items += [Paragraph('', style_bullet)] * (max_len - len(rec_items))

    sym_col = [[Paragraph('Observed Indicators / Symptoms', style_h3)]] + \
              [[item] for item in sym_items]
    rec_col = [[Paragraph('Clinical Recommendations', style_h3)]] + \
              [[item] for item in rec_items]

    sym_table = Table(sym_col, colWidths=[(doc.width / 2) - 5])
    rec_table = Table(rec_col, colWidths=[(doc.width / 2) - 5])

    for t, bg in [(sym_table, colors.HexColor('#fdfefe')),
                  (rec_table, colors.HexColor('#f9f9f9'))]:
        t.setStyle(TableStyle([
            ('BOX',           (0,0), (-1,-1), 0.5, BORDER_GRAY),
            ('BACKGROUND',    (0,0), (-1,-1), bg),
            ('LEFTPADDING',   (0,0), (-1,-1), 10),
            ('RIGHTPADDING',  (0,0), (-1,-1), 10),
            ('TOPPADDING',    (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
            ('BACKGROUND',    (0,0), (0,0), LIGHT_GRAY),
        ]))

    side_by_side = Table([[sym_table, rec_table]],
                         colWidths=[(doc.width/2)-2, (doc.width/2)-2],
                         spaceBefore=0)
    side_by_side.setStyle(TableStyle([
        ('LEFTPADDING',  (0,0), (-1,-1), 2),
        ('RIGHTPADDING', (0,0), (-1,-1), 2),
        ('TOPPADDING',   (0,0), (-1,-1), 0),
        ('BOTTOMPADDING',(0,0), (-1,-1), 0),
    ]))
    story.append(side_by_side)
    story.append(Spacer(1, 12))

    # ──────────────────────────────────────────────
    # SECTION 6: DISCLAIMER
    # ──────────────────────────────────────────────
    disclaimer_text = (
        '<b>IMPORTANT DISCLAIMER:</b> This report is generated by an AI-based '
        'image classification system (V-Net) and is intended for informational '
        'and research purposes only. It does <b>NOT</b> constitute a medical '
        'diagnosis. All findings must be reviewed and confirmed by a qualified '
        'radiologist or physician before any clinical decisions are made. '
        'Do not use this report as a substitute for professional medical advice, '
        'diagnosis, or treatment.'
    )
    disclaimer_style = ParagraphStyle('Disclaimer',
        fontSize=8, fontName='Helvetica',
        textColor=colors.HexColor('#6e2f2f'),
        leading=13, alignment=TA_JUSTIFY)

    disclaimer_table = Table(
        [[Paragraph(disclaimer_text, disclaimer_style)]],
        colWidths=[doc.width]
    )
    disclaimer_table.setStyle(TableStyle([
        ('BOX',           (0,0), (-1,-1), 0.5, colors.HexColor('#c0392b')),
        ('BACKGROUND',    (0,0), (-1,-1), colors.HexColor('#fdf2f2')),
        ('LEFTPADDING',   (0,0), (-1,-1), 12),
        ('RIGHTPADDING',  (0,0), (-1,-1), 12),
        ('TOPPADDING',    (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(disclaimer_table)
    story.append(Spacer(1, 8))

    # Footer
    story.append(Paragraph(
        f'Generated by V-Net Lung Disease Detector  |  Report ID: {report_id}  |  {report_date}',
        style_center
    ))

    # ── Build PDF ──
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()   # Return raw bytes