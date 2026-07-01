import sys
import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, 
    Spacer, Table, TableStyle, FrameBreak, Preformatted
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

def build_pdf(filename="ManjunathPatil_manjunathpatil3155_gmail_com_Eightfold.pdf"):
    # 0.5 inch margins
    margin = 36  # 0.5 * 72
    doc = BaseDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin
    )
    
    # Page dimensions
    page_width, page_height = letter
    content_width = page_width - 2 * margin
    content_height = page_height - 2 * margin
    
    # Frame layout allocations
    # Header: top full width
    header_height = 55
    # Footer: bottom full width
    footer_height = 42
    # Spacer heights
    gap = 8
    
    # Columns height
    column_height = content_height - header_height - footer_height - 2 * gap
    column_width = (content_width - 18) / 2  # 18pt gap
    
    # Setup Frames
    # 1. Header Frame
    header_frame = Frame(
        margin,
        page_height - margin - header_height,
        content_width,
        header_height,
        id='header',
        topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0
    )
    
    # 2. Left Column Frame
    left_frame = Frame(
        margin,
        margin + footer_height + gap,
        column_width,
        column_height,
        id='left_col',
        topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0
    )
    
    # 3. Right Column Frame
    right_frame = Frame(
        margin + column_width + 18,
        margin + footer_height + gap,
        column_width,
        column_height,
        id='right_col',
        topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0
    )
    
    # 4. Footer Frame
    footer_frame = Frame(
        margin,
        margin,
        content_width,
        footer_height,
        id='footer',
        topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0
    )
    
    # Set up template
    template = PageTemplate(
        id='one_page_layout',
        frames=[header_frame, left_frame, right_frame, footer_frame]
    )
    doc.addPageTemplates([template])
    
    # Styles
    styles = getSampleStyleSheet()
    
    # Custom Palette
    primary_color = colors.HexColor('#0F172A')   # Slate 900
    secondary_color = colors.HexColor('#475569') # Slate 600
    accent_color = colors.HexColor('#1E3A8A')    # Dark Blue
    bg_light = colors.HexColor('#F8FAFC')        # Slate 50
    border_color = colors.HexColor('#E2E8F0')    # Slate 200
    
    # Base Typography
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        textColor=primary_color,
        spaceAfter=3
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=secondary_color
    )
    
    h1_style = ParagraphStyle(
        'SectionH1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=12,
        textColor=accent_color,
        spaceBefore=5,
        spaceAfter=3,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.8,
        leading=10,
        textColor=primary_color,
        spaceAfter=3
    )
    
    bullet_style = ParagraphStyle(
        'BulletCustom',
        parent=body_style,
        leftIndent=10,
        firstLineIndent=-6,
        spaceAfter=2
    )
    
    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=5.8,
        leading=7.2,
        textColor=colors.HexColor('#0F172A')
    )
    
    footer_text_style = ParagraphStyle(
        'FooterText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=6.5,
        leading=8.5,
        textColor=secondary_color
    )
    
    story = []
    
    # --- HEADER ---
    story.append(Paragraph("Multi-Source Candidate Data Transformer — Technical Design", title_style))
    story.append(Paragraph("Manjunath Patil  |  manjunathpatil3155@gmail.com  |  Eightfold AI Engineering Intern (Jul–Dec 2026)", subtitle_style))
    story.append(Spacer(1, 4))
    
    # Draw a line below the header
    line_table = Table([[""]], colWidths=[content_width], rowHeights=[1])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 1, secondary_color),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(line_table)
    story.append(FrameBreak())
    
    # --- LEFT COLUMN ---
    story.append(Paragraph("Section 1: Pipeline Architecture", h1_style))
    
    # Programmatic vector architecture diagram using ReportLab Drawing
    draw = Drawing(column_width, 212)
    # Background bounding box
    draw.add(Rect(0, 0, column_width, 212, fillColor=bg_light, strokeColor=border_color, strokeWidth=0.5))
    
    # Title / Top Label
    draw.add(String(130.5, 198, "[ Raw Sources: CSV, ATS JSON, GitHub API, Recruiter Notes ]", 
                    fontName='Helvetica-Bold', fontSize=6.2, textAnchor='middle', fillColor=primary_color))
    
    # Arrow 1
    draw.add(Line(130.5, 192, 130.5, 180, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(String(134.5, 183, "raw files", fontName='Helvetica', fontSize=5.8, fillColor=secondary_color))
    draw.add(Line(130.5, 180, 128.0, 183, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(Line(130.5, 180, 133.0, 183, strokeColor=secondary_color, strokeWidth=0.5))
    
    # Box 1: LAYER 1 -- INGEST
    draw.add(Rect(20, 138, 221, 42, rx=3, ry=3, fillColor=colors.white, strokeColor=border_color, strokeWidth=0.5))
    draw.add(String(26, 170, "LAYER 1 -- INGEST", fontName='Helvetica-Bold', fontSize=6.5, fillColor=accent_color))
    draw.add(String(26, 159, "One adapter per source. _safe_extract() wraps all.", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    draw.add(String(26, 148, "Bad source -> [] not crash (pipeline continues robustly).", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    
    # Arrow 2
    draw.add(Line(130.5, 138, 130.5, 113, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(String(134.5, 127, "EvidenceRecord objects", fontName='Helvetica', fontSize=5.8, fillColor=secondary_color))
    draw.add(String(134.5, 118, "(source, method, field, raw_value)", fontName='Helvetica', fontSize=5.8, fillColor=secondary_color))
    draw.add(Line(130.5, 113, 128.0, 116, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(Line(130.5, 113, 133.0, 116, strokeColor=secondary_color, strokeWidth=0.5))
    
    # Box 2: LAYER 2 -- CANONICAL ENGINE
    draw.add(Rect(20, 71, 221, 42, rx=3, ry=3, fillColor=colors.white, strokeColor=border_color, strokeWidth=0.5))
    draw.add(String(26, 103, "LAYER 2 -- CANONICAL ENGINE", fontName='Helvetica-Bold', fontSize=6.5, fillColor=accent_color))
    draw.add(String(26, 92, "1. Normalize  2. Identity Resolution (email/phone)", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    draw.add(String(26, 81, "3. Survivorship Merge (trust table)  4. Confidence", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    
    # Arrow 3
    draw.add(Line(130.5, 71, 130.5, 56, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(String(134.5, 61, "CanonicalProfile (golden record)", fontName='Helvetica', fontSize=5.8, fillColor=secondary_color))
    draw.add(Line(130.5, 56, 128.0, 59, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(Line(130.5, 56, 133.0, 59, strokeColor=secondary_color, strokeWidth=0.5))
    
    # Box 3: LAYER 3 -- PROJECTION
    draw.add(Rect(20, 20, 221, 36, rx=3, ry=3, fillColor=colors.white, strokeColor=border_color, strokeWidth=0.5))
    draw.add(String(26, 45, "LAYER 3 -- PROJECTION", fontName='Helvetica-Bold', fontSize=6.5, fillColor=accent_color))
    draw.add(String(26, 34, "Runtime config reshapes output. Validate dynamic schema.", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    draw.add(String(26, 25, "Strict policy check: required + omit -> ProjectionError.", fontName='Helvetica', fontSize=6.0, fillColor=primary_color))
    
    # Arrow 4 (Output)
    draw.add(Line(130.5, 20, 130.5, 5, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(String(134.5, 10, "Projected JSON (validated)", fontName='Helvetica', fontSize=5.8, fillColor=secondary_color))
    draw.add(Line(130.5, 5, 128.0, 8, strokeColor=secondary_color, strokeWidth=0.5))
    draw.add(Line(130.5, 5, 133.0, 8, strokeColor=secondary_color, strokeWidth=0.5))
    
    story.append(draw)
    story.append(Spacer(1, 4))
    
    story.append(Paragraph("Section 2: Normalization Rules", h1_style))
    
    # Table of Normalization Rules
    # Column widths for the rules table
    cell_w_field = 58
    cell_w_rule = column_width - cell_w_field - 6
    
    table_hdr_style = ParagraphStyle('TblHdr', parent=body_style, fontName='Helvetica-Bold', textColor=colors.white)
    table_cell_style = ParagraphStyle('TblCell', parent=body_style, fontSize=6.8, leading=8.2)
    table_cell_bold_style = ParagraphStyle('TblCellB', parent=table_cell_style, fontName='Helvetica-Bold')
    
    norm_data = [
        [Paragraph("Field", table_hdr_style), Paragraph("Normalization & Extraction Rules", table_hdr_style)],
        [Paragraph("phones", table_cell_bold_style), Paragraph("Parsed to E.164 via Google's library. If no country code, defaults to region IN; tagged as assumed_default_region in provenance.", table_cell_style)],
        [Paragraph("dates", table_cell_bold_style), Paragraph("Normalized to YYYY-MM or YYYY (year-only, never inflated to January). 'present' or 'current' maps to null (active status).", table_cell_style)],
        [Paragraph("skills", table_cell_bold_style), Paragraph("Alias resolution (~100 mapping keys: e.g. js/es6 -> JavaScript, k8s -> Kubernetes). Unknowns title-cased and passed through.", table_cell_style)],
        [Paragraph("emails", table_cell_bold_style), Paragraph("Lowercased and trimmed. Sorted by confidence descending, guaranteeing emails[0] is always the highest-confidence email.", table_cell_style)],
        [Paragraph("country", table_cell_bold_style), Paragraph("ISO-3166 alpha-2. Set only from structured fields or clear 'City, CC' pattern. Never guessed from a city name.", table_cell_style)],
        [Paragraph("candidate_id", table_cell_bold_style), Paragraph("SHA-256 of sorted(emails) + normalized_name. If emails are missing, adds source keys (GitHub/ATS IDs) to prevent collisions.", table_cell_style)],
    ]
    
    norm_table = Table(norm_data, colWidths=[cell_w_field, cell_w_rule])
    norm_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), accent_color),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, bg_light]),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 1.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1.5),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(norm_table)
    story.append(Spacer(1, 2))
    
    # --- Source Trust & Survivorship ---
    story.append(Paragraph("Section 3: Source Trust & Survivorship", h1_style))
    story.append(Paragraph("<b>Survivorship operates field-level (MDM golden record pattern). Different sources win for different fields of the same candidate.</b>", body_style))
    
    # Source trust table
    trust_hdr_1 = Paragraph("Field Category", table_hdr_style)
    trust_hdr_2 = Paragraph("Trust Order (Source / Weight)", table_hdr_style)
    
    trust_data = [
        [trust_hdr_1, trust_hdr_2],
        [Paragraph("Name & Contact", table_cell_bold_style), Paragraph("CSV (0.90) &rarr; ATS (0.85) &rarr; GitHub (0.70) &rarr; Notes (0.60)", table_cell_style)],
        [Paragraph("Skills", table_cell_bold_style), Paragraph("GitHub (0.90) &rarr; ATS (0.70) &rarr; CSV (0.60) &rarr; Notes (0.50)", table_cell_style)],
        [Paragraph("Headline & Title", table_cell_bold_style), Paragraph("ATS (0.85) &rarr; CSV (0.80) &rarr; GitHub (0.80) &rarr; Notes (0.50)", table_cell_style)],
    ]
    trust_table = Table(trust_data, colWidths=[cell_w_field + 22, column_width - cell_w_field - 28])
    trust_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), secondary_color),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, bg_light]),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 1.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1.5),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(trust_table)
    story.append(Spacer(1, 3))
    
    story.append(Paragraph("• <b>List fields</b> (emails, phones, skills): union of all unique evidence, sorted by descending field confidence.", bullet_style))
    story.append(Paragraph("• <b>Scalar fields</b> (name, headline): highest trust wins. Tie-break: most complete value, then alphabetical source name for determinism.", bullet_style))
    
    story.append(FrameBreak())
    
    # --- RIGHT COLUMN ---
    story.append(Paragraph("Section 4: Confidence Formula", h1_style))
    story.append(Paragraph("<b>field_confidence = source_trust &times; extraction_certainty &times; agreement_boost</b>", body_style))
    story.append(Paragraph("• <b>extraction_certainty</b>: 1.0 direct field, 0.7 regex/parsed, 0.5 inferred.", bullet_style))
    story.append(Paragraph("• <b>agreement_boost</b>: min(1.0, 0.85 + 0.15 &times; agreeing source count).", bullet_style))
    story.append(Paragraph("• <b>overall_confidence</b>: weighted mean based on field importance (name=3, email=3, phone=2, skills=2, headline=1, location=1).", bullet_style))
    story.append(Paragraph("• <b>Bands</b>: 0.85–1.0 High | 0.60–0.84 Medium | 0.30–0.59 Low | null = unknown.", bullet_style))
    
    story.append(Paragraph("Section 5: Configurable Output (The Required Twist)", h1_style))
    story.append(Paragraph("Layer 3 reads a runtime JSON config. Same pipeline engine, zero code changes. Supports field selection, renaming/remapping via <i>from</i> path, four path shapes (plain, dot, array-index like <i>emails[0]</i>, array-map like <i>skills[].name</i>), custom normalization, and missing value policy (null, omit, or error).", body_style))
    story.append(Paragraph("<b>Critical rule</b>: <i>required: true</i> + <i>on_missing: 'omit'</i> raises a <b>ProjectionError</b>. Silently dropping a required field is itself a 'confidently wrong' failure mode which this pipeline is built to prevent.", body_style))
    
    story.append(Paragraph("Section 6: Edge Cases Handled", h1_style))
    story.append(Paragraph("1. <b>Missing/corrupt source</b>: safe extraction catches all exceptions, logs warning, returns []. One bad source never crashes the batch.", bullet_style))
    story.append(Paragraph("2. <b>Same person, conflicting values</b>: email-first Union-Find clustering. Field survivorship wins, and losing values are preserved in the provenance audit trail.", bullet_style))
    story.append(Paragraph("3. <b>GitHub API failures</b>: 404 &rarr; <i>not_found</i>; 403 with zero rate-limit-remaining &rarr; <i>rate_limited</i>, non-zero &rarr; <i>forbidden</i>; 429 &rarr; <i>rate_limited</i>; 401 &rarr; <i>auth_required</i> (logs token hint). Robustly continues.", bullet_style))
    story.append(Paragraph("4. <b>Name-only overlap</b>: logged as <i>potential_match</i> for review, never auto-merged. Fusing two candidates of the same name is a catastrophic hiring failure.", bullet_style))
    
    story.append(Paragraph("Section 7: Deliberate Descoping", h1_style))
    story.append(Paragraph("• <b>LinkedIn</b>: No public API without partnership; scraping violates ToS.", bullet_style))
    story.append(Paragraph("• <b>Resume PDF/DOCX</b>: Prose-to-structure parsing is a distinct NLP problem; shipping a brittle parser is dishonest.", bullet_style))
    story.append(Paragraph("• <b>Scale</b>: Email-domain blocking before clustering is documented for production volume; O(n²) is fine at assignment test scale.", bullet_style))
    
    story.append(Paragraph("Section 8: Verification & Testing", h1_style))
    story.append(Paragraph("• <b>72 Test Cases</b>: 27 normalizer tests, 11 edge case tests, 34 hard stress cases.", bullet_style))
    story.append(Paragraph("• <b>Determinism</b>: Assures byte-identical output serialization for same inputs (no random IDs).", bullet_style))
    story.append(Paragraph("• <b>Garbage Isolation</b>: Verified crash-free execution on malformed, binary, or structured-mismatch files.", bullet_style))
    story.append(Paragraph("• <b>Validation</b>: Assures compliance via Pydantic canonical models and dynamic runtime schema checks.", bullet_style))
    
    story.append(FrameBreak())
    
    # --- FOOTER ---
    footer_text = (
        "<b>Sources:</b> Recruiter CSV + ATS JSON (structured) | GitHub API + Recruiter Notes (unstructured) &mdash; 4 of 6 options, &ge;1 from each required group.<br/>"
        "<b>Constraints:</b> deterministic (same inputs &rarr; byte-identical output, verified by test), robust (zero crashes on garbage inputs), explainable (every field traceable to source and method in provenance)."
    )
    story.append(Paragraph(footer_text, footer_text_style))
    
    # Build document
    doc.build(story)

if __name__ == '__main__':
    build_pdf()
