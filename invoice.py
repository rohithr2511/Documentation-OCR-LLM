import fitz  # PyMuPDF
from PIL import Image
import pytesseract
import requests
import json
import os
import cv2
import re
import numpy as np
from io import BytesIO
import base64
from typing import List, Dict
from json_repair import repair_json
from rapidfuzz import fuzz
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import tempfile

app = Flask(__name__)

# --- CONFIGURATION ---
OLLAMA_API_BASE = "https://ollama2.havenify.ai/v1"
MODEL_NAME = "llama3.2-vision:latest"
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'tiff', 'bmp', 'gif'}
UPLOAD_FOLDER = tempfile.mkdtemp()

# Expected invoice schema
INVOICE_SCHEMA = {
    "invoice_number": "string",
    "issue_date": "string (YYYY-MM-DD)",
    "due_date": "string (YYYY-MM-DD)",
    "vendor_name": "string",
    "vendor_address": "string",
    "vendor_GSTIN_number": "string",
    "customer_name": "string",
    "customer_address": "string",
    "customer_GSTIN_number": "string",
    "items": [
        {
            "product_id": "number",
            "product_name": "string",
            "description": "string",
            "HSN_Code": "string",
            "quantity": "number",
            "unit_price": "number",
            "amount": "number",
            "total": "number",
            "uom": "string (unit of measure)",
            "taxes": [
                {
                    "code": "string (e.g., CGST, SGST, IGST)",
                    "rate": "number (percentage)",
                    "amount": "number"
                }
            ],
            "subTotal": "number",
            "taxTotal": "number",
            "total": "number"
        }
    ],
    "subtotal": "number",
    "tax": "number",
    "total_amount": "number",
    "currency": "string",
    "payment_terms": "string",
    "notes": "string"
}

# --- INVOICE DETECTION SETTINGS ---
INVOICE_KEYWORDS = [
    'invoice', 'invoice number','bill', 'amount due', 'total', 'subtotal', 'due date',
    'payment terms', 'tax', 'vat', 'gst', 'invoice no', 'inv-', 'po #',
    'purchase order', 'billing address', 'account number', 'payment due',
    'issued date', 'reference number', 'itemized', 'quantity', 'unit price',
    'description', 'line total', 'balance due', 'receipt', 'debit note'
]

CURRENCY_SYMBOLS = r'[$€£₹¥]'

INVOICE_ID_PATTERNS = [
    r'inv[-_\s]?\d+',
    r'invoice[-_\s]?\d+',
    r'#\d{4,}',
    r'bill[-_\s]?\d+'
]

# --- HELPER FUNCTIONS ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_supported_image(file_path: str) -> bool:
    ext = os.path.splitext(file_path)[1].lower()
    return ext in {'.png', '.jpg', '.jpeg', '.tiff', '.bmp', '.gif'}

def is_pdf(file_path: str) -> bool:
    return os.path.splitext(file_path)[1].lower() == '.pdf'

def preprocess_image_for_ocr(np_image):
    gray = cv2.cvtColor(np_image, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return thresh

def ocr_image(image: Image.Image) -> str:
    cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    processed = preprocess_image_for_ocr(cv_image)
    return pytesseract.image_to_string(processed)

def is_likely_invoice(text: str) -> bool:
    if not text or len(text.strip()) < 50:
        return False
    text_lower = text.lower()
    found_keywords = sum(1 for word in INVOICE_KEYWORDS if word in text_lower)
    found_patterns = 0
    for pattern in INVOICE_ID_PATTERNS:
        if re.search(pattern, text_lower):
            found_patterns += 1
    if re.search(CURRENCY_SYMBOLS, text):
        found_patterns += 1
    if re.search(r'total.*?\$?\s?\d+[\.,]\d{2}', text_lower):
        found_patterns += 1
    return found_keywords >= 2 and found_patterns >= 1

def load_images_from_file(file_path: str) -> List[Image.Image]:
    images = []
    if is_pdf(file_path):
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            mat = fitz.Matrix(200 / 72, 200 / 72)
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            img = Image.open(BytesIO(img_data))
            images.append(img)
        doc.close()
        print(f"Loaded {len(images)} page(s) from PDF")
    elif is_supported_image(file_path):
        print("Loading image file")
        images = [Image.open(file_path)]
    else:
        raise ValueError(f"Unsupported file type: {file_path}")
    return images

def image_to_base64(image: Image.Image) -> str:
    buffered = BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

def extract_with_llm(image: Image.Image, ocr_text: str, page_num: int) -> Dict:
    url = f"{OLLAMA_API_BASE}/chat/completions"
    headers = {"Content-Type": "application/json"}
    schema_str = json.dumps(INVOICE_SCHEMA, indent=2)
    prompt = f"""
You are an expert invoice parser. Analyze the image and OCR text to extract accurate structured data. This invoice may have varying layouts, field names, and structures, but your task is to map the information to the provided schema.

**OCR Text (for reference):**
{ocr_text[:2000]}

**Instructions:**
- Return ONLY a JSON object matching the schema below.
- DO NOT wrap the response in markdown (no ```json or ```).
- DO NOT include explanations or notes.
- If a field is missing, use null.
- Format dates as YYYY-MM-DD.
- Parse numbers correctly (e.g., 1,234.56 → 1234.56).
- Escape quotes properly in strings.
- Ensure the JSON is valid and parseable.
- If variations exist → details go in variations, else keep at item level
- **Group variations of the same product under a single `product` entry in the `items` list.**

**Schema:**
{schema_str}
"""
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_to_base64(image)}"
                        }
                    }
                ]
            }
        ],
        "max_tokens": 2048,
        "temperature": 0.1,
        "response_format": {"type": "json_object"}
    }
    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        content = response.json()['choices'][0]['message']['content'].strip()
        if content.startswith("```json"):
            content = content[7:-3]
        elif content.startswith("```"):
            content = content[3:-3]
        try:
            result = repair_json(content, return_objects=True)
            if not isinstance(result, dict):
                raise ValueError("Not a valid dict")
        except Exception:
            print("JSON repair failed. Using fallback.")
            result = {
                "error": "Failed to parse",
                "raw_response_truncated": content[:500] + "...",
                "source_page": page_num + 1
            }
    except Exception as e:
        print(f"API error on page {page_num}: {e}")
        result = {"error": "Request failed", "exception": str(e), "source_page": page_num + 1}
    result.setdefault("source_page", page_num + 1)
    return result

def evaluate_accuracy(extracted: Dict, ocr_text: str) -> List[Dict]:
    accuracy_report = []
    text = ocr_text.lower()
    def check_field(field_name, value):
        if not value or not isinstance(value, str):
            return None
        score = fuzz.partial_ratio(value.lower(), text)
        return {"field": field_name, "value": value, "score": score}
    fields_to_check = [
        "invoice_number", "vendor_company_name", "customer_company_name",
        "total_amount", "product_name"
    ]
    for field in fields_to_check:
        val = extracted.get(field)
        result = check_field(field, str(val) if val is not None else None)
        if result:
            accuracy_report.append(result)
    if isinstance(extracted.get("items"), list) and extracted["items"]:
        item = extracted["items"][0]
        for key in ["product_name", "description", "HSN_Code", "uom"]:
            result = check_field(f"items[0].{key}", str(item.get(key, "")))
            if result:
                accuracy_report.append(result)
    return accuracy_report

@app.route('/parse-invoice', methods=['POST'])
def parse_invoice():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    
    if not allowed_file(file.filename):
        return jsonify({"error": "File type not allowed"}), 400
    
    try:
        # Save the uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(temp_path)
        
        # Process the file
        images = load_images_from_file(temp_path)
        first_page_img = images[0]
        ocr_text = ocr_image(first_page_img)
        
        if not is_likely_invoice(ocr_text):
            return jsonify({
                "error": "This does not appear to be an invoice",
                "details": "The document lacks sufficient invoice characteristics"
            }), 400
        
        results = []
        for i, img in enumerate(images):
            ocr_text_page = ocr_image(img)
            data = extract_with_llm(img, ocr_text_page, i)
            accuracy = evaluate_accuracy(data, ocr_text_page)
            data["accuracy_report"] = accuracy
            avg_score = np.mean([r["score"] for r in accuracy]) if accuracy else -1
            data["Accuracy_score"] = avg_score
            results.append(data)
        
        # Clean up
        os.remove(temp_path)
        
        # Return the first result if only one page, else return array
        if len(results) == 1:
            return jsonify(results[0])
        return jsonify(results)
    
    except Exception as e:
        return jsonify({
            "error": "Processing failed",
            "details": str(e)
        }), 500

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "version": "1.0"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)