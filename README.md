# **Invoice Parsing API (OCR + LLM)**

An intelligent **Flask-based API** for parsing and validating invoices using **OCR (PyTesseract)** and **LLM-powered extraction**.
This project automatically detects if a document is a real invoice, extracts structured data following a predefined schema, and evaluates the extraction accuracy.

---

## **📌 Overview**

The Invoice Parsing API is designed to handle a variety of invoice formats with different layouts and field names.
It combines:

* **OCR (Optical Character Recognition)** to read text from images and PDFs.
* **Computer Vision preprocessing** to enhance text recognition accuracy.
* **Large Language Model (LLM)** for intelligent mapping of extracted data to a structured schema.
* **Invoice authenticity detection** to ensure valid input.
* **Accuracy evaluation** to measure field-level extraction quality.

---

## **✨ Key Features**

### 1. **Multi-Format Input Support**

* Accepts PDF and popular image formats: `.png`, `.jpg`, `.jpeg`, `.tiff`, `.bmp`, `.gif`.
* Supports both **single-page** and **multi-page** invoices.

### 2. **Smart Invoice Detection**

* Uses **keyword matching**, **currency symbol detection**, and **ID pattern recognition** to confirm if the file is a likely invoice.
* Avoids processing irrelevant or non-invoice documents.

### 3. **High-Accuracy OCR**

* Preprocessing with **OpenCV**: grayscale conversion, Gaussian blur, and adaptive thresholding for cleaner text extraction.
* Uses **Tesseract OCR** for multilingual text recognition.

### 4. **LLM-Powered Data Extraction**

* Extracts data using **LLaMA 3.2 Vision model** (or any compatible vision-enabled LLM API).
* Maps results to a **predefined JSON schema** for consistent, machine-readable output.
* Groups product variations under a single product entry.
* Handles missing fields gracefully (sets them to `null`).

### 5. **Predefined JSON Schema**

* Covers essential invoice details:

  * Invoice metadata (number, dates, currency, payment terms)
  * Vendor and customer details (names, addresses, GSTINs)
  * Itemized list with product details, HSN codes, quantities, taxes, and totals
  * Subtotal, tax, and grand total amounts
  * Notes and additional terms

### 6. **Accuracy Evaluation**

* Uses **fuzzy string matching (RapidFuzz)** to compare extracted fields against OCR text.
* Returns an **accuracy report** with scores for key fields.
* Calculates an overall **accuracy score** for each page.

### 7. **REST API Endpoints**

#### **`POST /parse-invoice`**

* Accepts a file upload.
* Detects if it’s a valid invoice.
* Extracts structured data.
* Returns accuracy metrics alongside extracted fields.

#### **`GET /health`**

* Returns the API health status and version.

---

## **🛠️ Technology Stack**

| Component                | Technology Used      |
| ------------------------ | -------------------- |
| **Framework**            | Flask                |
| **OCR**                  | PyTesseract, OpenCV  |
| **LLM Integration**      | LLaMA 3.2 Vision API |
| **PDF/Image Processing** | PyMuPDF, Pillow      |
| **String Matching**      | RapidFuzz            |
| **JSON Repair**          | json\_repair         |
| **Data Format**          | JSON                 |

---

## **📂 How It Works**

1. **File Upload** – User sends a PDF or image via `/parse-invoice`.
2. **Preprocessing** – The system converts PDF pages to images (if needed) and applies image cleanup filters.
3. **OCR Extraction** – Text is extracted using Tesseract.
4. **Invoice Detection** – The system checks for keywords, currency, and invoice ID patterns to confirm validity.
5. **LLM Parsing** – Both OCR text and the invoice image are sent to the LLM, which returns a JSON structured output.
6. **Data Cleaning** – The JSON is repaired and validated against the schema.
7. **Accuracy Scoring** – Extracted data is compared against OCR text to measure accuracy.
8. **Response** – Returns extracted invoice details along with accuracy metrics.

---

## **🚀 Example Output**

The API returns:

* Structured invoice data matching the schema
* Page number of extraction
* Accuracy report for key fields
* Overall accuracy score per page

---

## **🔒 Error Handling & Validations**

* Rejects unsupported file types.
* Rejects documents that don’t meet invoice criteria.
* Handles API errors gracefully and returns error messages.
* Uses JSON repair in case of malformed LLM output.

---

## **📈 Future Enhancements**

* Multi-language OCR support for non-English invoices.
* Batch processing for large invoice sets.
* Automatic currency detection & conversion.
* Integration with accounting software (QuickBooks, Xero, SAP).
* Enhanced fraud detection using AI-based document analysis.
* Self-learning field mapping for non-standard invoice formats.

If you want, I can now **add a polished “Features” diagram and an API flowchart** to make your README more visually appealing for GitHub. That would make it look like a professional SaaS product. Would you like me to create those diagrams?
