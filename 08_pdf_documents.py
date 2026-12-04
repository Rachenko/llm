"""สัปดาห์ 3 - ตัวอย่างที่ 8: ให้ RAG อ่านเอกสาร PDF

เอกสารบริษัทจริงส่วนใหญ่เป็น PDF ไม่ใช่ markdown
ไฟล์ data/performance-review-2569.pdf คือคู่มือประเมินผลงานและขึ้นเงินเดือน 4 หน้า

ขั้นตอน: อ่านข้อความทีละหน้า -> หั่นเป็นชิ้นละ ~500 ตัวอักษร (มี overlap) -> embed -> เก็บพร้อมเลขหน้า
ใช้ PyMuPDF อ่าน PDF เพราะอ่านสระและวรรณยุกต์ภาษาไทยได้ถูก (บาง library เช่น pypdf อ่านแล้ววรรณยุกต์หาย)

รัน: python 08_pdf_documents.py
"""

import ollama
import pymupdf

from rag_utils import CHAT_MODEL, DATA_FOLDER, RAG_SYSTEM_PROMPT, build_context
from vector_store import get_collection, load_pdf_chunks, search, source_label, sync_documents

pdf_path = DATA_FOLDER / "performance-review-2569.pdf"

# ---- ขั้นที่ 1: อ่านข้อความจาก PDF ----
with pymupdf.open(pdf_path) as pdf:
    print(f"{pdf_path.name} มี {pdf.page_count} หน้า")
    print("=== ข้อความหน้า 1 (300 ตัวอักษรแรก) ===")
    print(pdf[0].get_text()[:300], "\n")

# ---- ขั้นที่ 2: หั่นเป็นชิ้น ----
chunks = load_pdf_chunks(pdf_path)
print(f"=== หั่นได้ {len(chunks)} ชิ้น ดู 2 ชิ้นแรก ===")
for chunk in chunks[:2]:
    print(f"--- หน้า {chunk['page']} ({len(chunk['text'])} ตัวอักษร) ---")
    print(chunk["text"], "\n")
print("สังเกต: 2 บรรทัดท้ายของชิ้นแรก ซ้ำอยู่ต้นชิ้นที่ 2 (overlap) ประโยคที่โดนตัดตรงรอยต่อจะไม่หาย\n")

# ---- ขั้นที่ 3: เก็บเข้า database แล้วถาม ----
collection = get_collection()
sync_documents(collection)

question = "ได้เกรด B จะขึ้นเงินเดือนกี่เปอร์เซ็นต์ และได้โบนัสกี่เท่า"
print(f"คำถาม: {question}")
found_chunks = search(collection, question, top_k=3)
for chunk in found_chunks:
    print(f"  {chunk['score']:.3f}  {source_label(chunk)}")

context = build_context(found_chunks)
response = ollama.chat(
    model=CHAT_MODEL,
    messages=[
        {"role": "system", "content": RAG_SYSTEM_PROMPT},
        {"role": "user", "content": f"เอกสารอ้างอิง:\n{context}\n\nคำถาม: {question}"},
    ],
    options={"temperature": 0},
)
print(f"\nโมเดล: {response['message']['content']}")
