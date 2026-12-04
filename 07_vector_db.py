"""สัปดาห์ 3 - ตัวอย่างที่ 7: เก็บ vector ใน ChromaDB (vector database)

Week 2 เก็บ vector ใน index.json แล้วเขียน loop เทียบเองทีละชิ้น ใช้ได้กับเอกสารไม่กี่สิบชิ้น
งานจริงมีเอกสารเป็นหมื่นเป็นแสนชิ้น จึงใช้ vector database ซึ่งค้นเร็วและกรอง (WHERE) ได้
ตัวอย่างนี้ใช้ ChromaDB เพราะติดตั้งด้วย pip ตัวเดียว ไม่ต้องลง server หรือ Docker

ติดตั้งก่อนรัน: pip install -r requirements.txt
รัน: python 07_vector_db.py
"""

import time

from vector_store import get_collection, search, source_label, sync_documents

collection = get_collection()

print("=== ขั้นที่ 1: เอาเอกสารใน data/ เข้า database ===")
start_time = time.time()
sync_documents(collection)
print(f"ใน database มี {collection.count()} ชิ้น (ใช้เวลา {time.time() - start_time:.1f} วินาที)")
print("ลองรันสคริปต์นี้ซ้ำ จะเร็วมาก เพราะเอกสารที่ไม่เปลี่ยนจะไม่ถูก embed ใหม่ (database เก็บไว้ในโฟลเดอร์ chroma_db/)\n")

question = "ต้องยื่นล่วงหน้ากี่วัน"

print(f'=== ขั้นที่ 2: ค้นทุกเอกสาร: "{question}" ===')
for chunk in search(collection, question, top_k=3):
    print(f"  {chunk['score']:.3f}  {source_label(chunk)}  {chunk['text'].splitlines()[1]}")
print("คำถามกว้างไป เลยเจอปนกันหลายเรื่อง\n")

print('=== ขั้นที่ 3: ค้นเฉพาะไฟล์ leave-policy.md (กรองด้วย metadata เหมือน WHERE ใน SQL) ===')
for chunk in search(collection, question, top_k=3, source="leave-policy.md"):
    print(f"  {chunk['score']:.3f}  {source_label(chunk)}  {chunk['text'].splitlines()[1]}")
print("งานจริงใช้แบบนี้กรองตามแผนก สิทธิ์ผู้ใช้ หรือวันที่เอกสาร ก่อนค้นด้วยความหมาย")
