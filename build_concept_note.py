from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT = Path(__file__).parent / "docs" / "smart_vending_machine_concept_note.docx"
OUT.parent.mkdir(parents=True, exist_ok=True)

BLUE, ACCENT, LIGHT, PALE, INK, MUTED = "1F4D78", "2E74B5", "E8EEF5", "F4F6F9", "172B4D", "5B677A"

def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr(); shd = tcPr.find(qn("w:shd"))
    if shd is None: shd = OxmlElement("w:shd"); tcPr.append(shd)
    shd.set(qn("w:fill"), fill)

def margins(cell):
    tcPr = cell._tc.get_or_add_tcPr(); tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None: tcMar = OxmlElement("w:tcMar"); tcPr.append(tcMar)
    for tag, val in (("top", 80), ("start", 120), ("bottom", 80), ("end", 120)):
        node = tcMar.find(qn(f"w:{tag}"))
        if node is None: node = OxmlElement(f"w:{tag}"); tcMar.append(node)
        node.set(qn("w:w"), str(val)); node.set(qn("w:type"), "dxa")

def table_geometry(table, widths):
    table.autofit = False; table.alignment = WD_TABLE_ALIGNMENT.LEFT
    pr = table._tbl.tblPr
    for tag, val in (("tblW", sum(widths)), ("tblInd", 120)):
        node = pr.find(qn(f"w:{tag}"))
        if node is None: node = OxmlElement(f"w:{tag}"); pr.append(node)
        node.set(qn("w:w"), str(val)); node.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid): grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol"); col.set(qn("w:w"), str(width)); grid.append(col)
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            tcPr = cell._tc.get_or_add_tcPr(); tcW = tcPr.find(qn("w:tcW"))
            if tcW is None: tcW = OxmlElement("w:tcW"); tcPr.append(tcW)
            tcW.set(qn("w:w"), str(widths[i])); tcW.set(qn("w:type"), "dxa")
            margins(cell); cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def repeat_header(row):
    trPr = row._tr.get_or_add_trPr(); node = OxmlElement("w:tblHeader")
    node.set(qn("w:val"), "true"); trPr.append(node)

def add_page_field(p):
    r = p.add_run(); begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
    r._r.extend([begin, instr, end])

def bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.add_run(text); p.paragraph_format.space_after = Pt(4); p.paragraph_format.line_spacing = 1.25

def numbered(doc, text):
    p = doc.add_paragraph(style="List Number"); p.add_run(text)
    p.paragraph_format.space_after = Pt(4); p.paragraph_format.line_spacing = 1.25

def callout(doc, label, text, fill=PALE):
    t = doc.add_table(rows=1, cols=1); table_geometry(t, [9360]); c = t.cell(0, 0); shade(c, fill)
    p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
    r = p.add_run(label + "  "); r.bold = True; r.font.color.rgb = RGBColor.from_string(BLUE)
    p.add_run(text); doc.add_paragraph().paragraph_format.space_after = Pt(0)

def data_table(doc, headers, rows, widths):
    t = doc.add_table(rows=1, cols=len(headers)); table_geometry(t, widths); t.style = "Table Grid"
    repeat_header(t.rows[0])
    for i, text in enumerate(headers):
        shade(t.rows[0].cells[i], LIGHT); p = t.rows[0].cells[i].paragraphs[0]
        p.paragraph_format.space_after = Pt(0); r = p.add_run(text); r.bold = True; r.font.color.rgb = RGBColor.from_string(BLUE)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            p = cells[i].paragraphs[0]; p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.1; p.add_run(str(text))
    return t

doc = Document(); sec = doc.sections[0]
sec.top_margin = Inches(0.8); sec.bottom_margin = Inches(0.75); sec.left_margin = Inches(1); sec.right_margin = Inches(1)
sec.header_distance = Inches(0.492); sec.footer_distance = Inches(0.492)

normal = doc.styles["Normal"]; normal.font.name = "Calibri"; normal.font.size = Pt(11); normal.font.color.rgb = RGBColor.from_string(INK)
normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.25
for name, size, color, before, after in (("Heading 1",16,ACCENT,18,10),("Heading 2",13,ACCENT,14,7),("Heading 3",12,BLUE,10,5)):
    s = doc.styles[name]; s.font.name = "Calibri"; s.font.size = Pt(size); s.font.bold = True; s.font.color.rgb = RGBColor.from_string(color)
    s.paragraph_format.space_before = Pt(before); s.paragraph_format.space_after = Pt(after); s.paragraph_format.keep_with_next = True
for name in ("List Bullet", "List Bullet 2", "List Number"):
    s = doc.styles[name]; s.font.name = "Calibri"; s.font.size = Pt(11); s.paragraph_format.space_after = Pt(4); s.paragraph_format.line_spacing = 1.25
    s.paragraph_format.left_indent = Inches(0.5 if name != "List Bullet 2" else 0.75); s.paragraph_format.first_line_indent = Inches(-0.25)

header = sec.header.paragraphs[0]; header.text = "SMART VENDING MACHINE  |  PROJECT CONCEPT NOTE"; header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
for r in header.runs: r.font.size = Pt(8); r.font.color.rgb = RGBColor.from_string(MUTED)
footer = sec.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
r = footer.add_run("Internal team reference  |  "); r.font.size = Pt(8); r.font.color.rgb = RGBColor.from_string(MUTED); add_page_field(footer)

p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); p.paragraph_format.space_after = Pt(3)
r = p.add_run("SMART VENDING MACHINE"); r.bold = True; r.font.size = Pt(27); r.font.color.rgb = RGBColor.from_string(INK)
p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(5)
r = p.add_run("Overall Project Concept Note"); r.font.size = Pt(18); r.font.color.rgb = RGBColor.from_string(ACCENT)
p = doc.add_paragraph("A shared technical and teamwork guide for the mechanical, PCB, 3D modeling, firmware, and software/Raspberry Pi groups.")
p.paragraph_format.space_after = Pt(12)
for r in p.runs: r.italic = True; r.font.color.rgb = RGBColor.from_string(MUTED)
callout(doc, "Purpose", "Give every member the same picture of the product, the system boundaries, the hand-off points between groups, and the conditions required for a safe, sensor-confirmed vend.")

doc.add_heading("1. Project idea in brief", 1)
doc.add_paragraph("The project is an automated smart vending machine that lets a customer choose products from a touchscreen kiosk, pay electronically, and receive the selected product from a physical dispensing mechanism. The machine combines a customer-facing web kiosk, a hosted backend, payment verification, inventory/order tracking, a Raspberry Pi machine gateway, an Arduino or similar microcontroller, motors, an XY gantry, and delivery sensors.")
doc.add_paragraph("The key design principle is separation of responsibilities: the backend is the source of truth for payment, inventory, and job state; the Raspberry Pi is the secure machine-side gateway; the microcontroller performs real-time motor and sensor control; and the mechanical/PCB/3D teams make the physical system reliable, serviceable, and safe.")
callout(doc, "Success definition", "A paid order is dispensed only when the physical delivery sensor confirms that the product reached the collection area. If homing, gripping, movement, or sensing fails, the system reports failure for assistance instead of falsely marking the order complete.", "EAF3F8")

doc.add_heading("2. System at a glance", 1)
data_table(doc, ["System block", "Main responsibility", "Primary owner"], [
    ("Customer kiosk", "Product catalog, cart, checkout, payment result, order progress", "Software + Raspberry Pi"),
    ("Hosted backend", "Products, machines, slots, inventory, orders, payments, dispense jobs, audit events", "Software"),
    ("Payment provider", "Hosted payment and server-side transaction verification", "Software"),
    ("Raspberry Pi gateway", "Runs kiosk and polls authorized jobs; keeps hardware off the public internet", "Software + Raspberry Pi"),
    ("MCU / firmware", "Homing, gantry motion, grab/release, sensor reading, serial protocol", "Firmware + PCB"),
    ("Physical machine", "Frame, shelves, tray, gantry, motors, wiring, service access", "Mechanical + 3D modeling"),
], [1700, 5400, 2260])
doc.add_heading("2.1 End-to-end operating flow", 2)
for text in [
    "The kiosk loads an online machine and its available catalog from the backend.",
    "The customer selects products and quantities; the backend creates the order and reserves inventory.",
    "The customer completes hosted Chapa payment. The backend verifies status, amount, currency, reference, and mode from the provider.",
    "Only after successful verification does the backend create queued dispense jobs; one job corresponds to an order item.",
    "The Pi bridge authenticates with the backend, claims the next queued job, and sends a command to the MCU over USB serial.",
    "The MCU homes the gantry, moves to calibrated slot coordinates, grips the product, releases it at the collection tray, and waits for delivery-sensor confirmation.",
    "The Pi reports the final result. The backend decrements inventory only for sensor-confirmed completion and updates customer-visible order status.",
]: numbered(doc, text)

doc.add_heading("3. Workstream responsibilities", 1)
doc.add_heading("3.1 Mechanical group", 2)
for text in [
    "Design the machine frame, shelves/slots, collection tray, gantry support, access doors, product guides, and service areas.",
    "Define safe travel limits and hard stops for X, Y, and pickup/grabber movement.",
    "Ensure the product can be gripped, moved without collision, and released into the collection area for the expected product sizes and weights.",
    "Provide mounting points and cable paths for motors, limit switches, delivery sensors, PCB, Raspberry Pi, power supplies, and emergency access.",
    "Document dimensions, tolerances, load assumptions, assembly sequence, and maintenance procedure.",
]: bullet(doc, text)
doc.add_heading("3.2 PCB / electronics group", 2)
for text in [
    "Design the power distribution and controller interface for the MCU, motor drivers, limit switches, grabber actuator, delivery sensor, and status indicators.",
    "Separate logic power and motor power appropriately; include fusing, grounding, connectors, protection, and emergency-stop behavior.",
    "Publish a pin map, schematic, PCB revision, connector legend, voltage/current budget, and wiring harness drawing.",
    "Test each input and output with the firmware team before full mechanical integration.",
    "Do not guess board pins, motor-driver ratings, sensor type, baud rate, or power isolation: confirm them experimentally and record them.",
]: bullet(doc, text)
doc.add_heading("3.3 3D modeling group", 2)
for text in [
    "Create the CAD model and assembly for the frame, shelves, gantry, carriage, grabber, tray, brackets, covers, and cable guides.",
    "Use the mechanical requirements as the source of truth for interfaces, hole patterns, clearances, and tolerances.",
    "Produce manufacturing drawings or export files for fabrication/3D printing, with part names and revision numbers.",
    "Verify motion envelopes and collision clearance in the assembled model, including access for maintenance.",
]: bullet(doc, text)
doc.add_heading("3.4 Firmware / MCU group", 2)
for text in [
    "Implement a deterministic command parser and idempotent command handling over newline-delimited USB serial.",
    "Home X, Y, and Z and verify their limit switches before a dispense sequence, according to the agreed operating policy.",
    "Move X left/right and Y up/down to the backend-provided slot coordinates; extend the Z-axis grabber to reach, pick, and release the product at the tray.",
    "Read and debounce grip, limit, and delivery sensors; enforce timeouts; stop safely on jam, invalid motion, or sensor failure.",
    "Return STARTED, progress, COMPLETED, or FAILED messages with command ID, sensor confirmation, event ID, error code, and useful error text.",
]: bullet(doc, text)
doc.add_heading("3.5 Software + Raspberry Pi group", 2)
for text in [
    "Maintain the React/Vite kiosk for catalog browsing, cart, checkout, payment result, and order-progress screens.",
    "Maintain the FastAPI backend for products, machine/slot configuration, orders, payments, inventory, dispense jobs, and machine events.",
    "Implement the Pi bridge: poll the authenticated MCU endpoint, translate the dispense job to serial, and post the final result back to the backend.",
    "Keep the Arduino off the public internet. Store the machine token only on the Pi, never in the frontend or firmware repository.",
    "Provide logging, retry/replay protection, health checks, deployment instructions, and operator/admin visibility for failures.",
]: bullet(doc, text)

doc.add_heading("4. Interfaces and shared contracts", 1)
doc.add_heading("4.1 Backend-to-Pi dispense contract", 2)
doc.add_paragraph("The backend endpoint GET /api/mcu/{machine_id}/dispense/next returns the next authorized job for an online machine. The Pi must send the X-Machine-Token header. The response contains the slot identifier, quantity, gantry profile, calibrated X/Y slot coordinates, the Z-axis pickup/reach distance (currently named pickup_height_mm), and sensor timeout.")
data_table(doc, ["Field", "Meaning / acceptance rule"], [
    ("job_id / command_id", "Unique job and replay-safe command identity; must be preserved end-to-end."),
    ("machine_slot_id / slot_code", "Identifies the product location whose calibrated gantry coordinates are used."),
    ("quantity", "Number of units to dispense; must be positive."),
    ("x_position_mm / y_position_mm", "Calibrated horizontal X and vertical Y pickup coordinates for the real machine frame."),
    ("pickup_height_mm", "Current backend field for the calibrated Z-axis grabber reach distance."),
    ("gantry_profile", "Current profile: XY_GRAB_RELEASE_V1."),
    ("sensor_timeout_seconds", "Maximum wait for delivery confirmation; default is 12 seconds, bounded by the API."),
], [2300, 7060])
doc.add_heading("4.2 Pi-to-MCU serial contract", 2)
doc.add_paragraph("The planned serial command is newline-delimited and must include an idempotent command ID. Example command:")
callout(doc, "Command", "DISPENSE_V2 command_id=<id> x_mm=<x> y_mm=<y> pickup_z_mm=<z> quantity=<quantity> sensor_timeout=<seconds>")
doc.add_paragraph("Example responses include STARTED command_id=<id> profile=XY_GRAB_RELEASE_V1 and COMPLETED command_id=<id> sensor_confirmed=true sensor_event_id=<id>. Failures must include a machine-readable error code. The final COMPLETED state is valid only when sensor_confirmed=true.")
doc.add_heading("4.3 Backend result contract", 2)
doc.add_paragraph("The Pi posts POST /api/mcu/{machine_id}/dispense/{job_id}/result. The backend verifies machine authentication, job identity, command ID, and job state. A sensor-confirmed completion decrements physical inventory and can complete the order. A timeout, jam, failed homing check, failed grip, or missing sensor signal becomes FAILED and releases the reserved quantity for review or recovery.")

doc.add_heading("5. Integration sequence", 1)
for text in [
    "Freeze the physical envelope: product dimensions, slot pitch, frame dimensions, tray location, axis travel, and service access.",
    "Freeze the electrical interface: selected MCU, motor drivers, sensors, power rails, connector names, pin map, and emergency-stop behavior.",
    "Create one calibrated prototype slot and one complete dispense path before scaling to all slots.",
    "Run firmware motion tests with no product, then with a dummy product, then with real products under supervised operation.",
    "Connect the Pi bridge to a development backend and validate job claim, serial execution, result posting, and idempotent retries.",
    "Validate the full payment-to-delivery path in Chapa test mode, including failed payment, payment review, dispense failure, partial failure, and repeated webhook/verification events.",
    "Perform a final acceptance test for every slot coordinate, product type, gantry axis, sensor, recovery path, and operator maintenance action.",
]: numbered(doc, text)

doc.add_heading("6. Definition of done", 1)
data_table(doc, ["Area", "Done when..."], [
    ("Mechanical", "All product slots, moving parts, tray, guards, access panels, hard stops, and service paths are assembled and tested without collision."),
    ("PCB / electrical", "Power, drivers, sensors, connectors, protection, grounding, and emergency-stop behavior are documented and bench-tested."),
    ("3D model", "The final assembly matches the fabricated machine; drawings/files are revisioned and include clearances and mounting interfaces."),
    ("Firmware", "Homing, motion, grip/release, timeout, error reporting, sensor confirmation, and replay-safe command behavior pass tests."),
    ("Software / Pi", "Kiosk, backend, payment verification, inventory, dispense job lifecycle, Pi bridge, logs, deployment, and failure handling pass end-to-end tests."),
    ("Team integration", "The project has one shared interface document, one calibration dataset, one test checklist, and a named owner for each unresolved issue."),
], [2100, 7260])

doc.add_heading("7. Main risks and controls", 1)
data_table(doc, ["Risk", "Control"], [
    ("Product jams or misses the tray", "Use guides and calibrated motion; require delivery-sensor confirmation; report FAILED on missing confirmation."),
    ("Motor or sensor electrical damage", "Use correct driver ratings, fusing, isolation, connector keying, current limits, and bench tests before connecting the full machine."),
    ("Duplicate dispense after retry", "Preserve command_id, make the serial command idempotent, and have the backend treat terminal jobs as immutable."),
    ("Payment marked successful but product not dispensed", "Keep payment, order, and dispense states separate; show PAYMENT_REVIEW or assistance state and provide operator reconciliation."),
    ("Geometry changes break software calibration", "Version the CAD and calibration dataset together; re-home and recalibrate after frame or slot changes."),
    ("Secrets exposed on the machine", "Keep provider secrets on the backend and the machine token only on the Pi; never place secrets in frontend code or firmware."),
], [3000, 6360])

doc.add_heading("8. Shared vocabulary", 1)
data_table(doc, ["Term", "Meaning"], [
    ("Slot", "A physical product location associated with a product and calibrated XYZ gantry coordinates."),
    ("Dispense job", "A backend record created after verified payment and used to coordinate one order item with the machine."),
    ("Pi bridge", "The Raspberry Pi process that claims backend jobs and communicates with the MCU."),
    ("MCU", "The microcontroller responsible for real-time motor and sensor control; it is not internet-facing."),
    ("Sensor-confirmed", "The delivery sensor has positively detected the product at the collection area."),
    ("Payment review", "A safe state for a verified payment that cannot be fulfilled because stock or machine configuration is invalid."),
], [2200, 7160])

callout(doc, "Team rule", "When one group changes a dimension, connector, sensor, command field, status, or calibration value, update the shared interface and notify the affected groups before integration testing.", "EAF3F8")
p = doc.add_paragraph("Reference basis: project source files including raspberry_pi/README.md, PAYMENT_DEPLOYMENT.md, the FastAPI MCU routes/schemas, dispense and payment services, and the React kiosk pages. This note is a team-level concept summary; implementation details remain subject to final hardware selection and testing.")
p.paragraph_format.space_before = Pt(12)
for r in p.runs: r.font.size = Pt(9); r.font.color.rgb = RGBColor.from_string(MUTED)

doc.core_properties.title = "Smart Vending Machine - Overall Project Concept Note"
doc.core_properties.subject = "Shared concept and integration guide"; doc.core_properties.author = "Project Team"
doc.save(OUT); print(OUT)
